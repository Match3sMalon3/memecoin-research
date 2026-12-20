#!/usr/bin/env python3
"""Bounded Q000 access test on a *development* recording, never a profit study.

Sample by signature within each kind. Report counts only. Do not sum the three
strata: a routed transaction can contribute to multiple venues. Nothing here
attributes a fee to an economic position or promotes a day through Q000.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import heapq
import json
from pathlib import Path
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "recorder"))
from canonical import accounts, b58decode
from public_rpc import Client, Unavailable
from q000_store import gzip, loads

# Snapshot, 17 Dec 2026. A match is evidence of an in-transaction System Program
# transfer to one of these accounts. Absence does NOT rule out a separate tip.
# https://docs.jito.wtf/lowlatencytxnsend/#gettipaccounts
JITO = frozenset("""
3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6jT
96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5
ADaUMid9yfUytqMBgopwjb2DTLSokTSzL1zt6iGPaS49
ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt
Cw8CFyM9FkoMi7K7Crf6HNQqf4uEMzpKw6QNghXLvLkY
DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh
DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL
HFqU5x63VTqvQss8hp11i4wVV8bD44PvwucfZ2bU7gRe
""".split())
SYSTEM = "11111111111111111111111111111111"
COMPUTE = "ComputeBudget111111111111111111111111111111"
KINDS = ("c", "a", "fail")
# Snapshot for the current probe only. Never extrapolate a historical base fee.
# https://solana.com/docs/core/fees/fee-structure
LAMPORTS_PER_SIGNATURE = 5000
PRECOMPILES = frozenset((
    "Ed25519SigVerify111111111111111111111111111",
    "KeccakSecp256k11111111111111111111111111111",
    "Secp256r1SigVerify1111111111111111111111111",
))


def priority(tx, keys):
    """Known part of meta.fee, never an additional debit. No implicit CU-limit estimate."""
    version = tx.get("version")
    if type(version) is int and version == 1:
        # SIMD-0385 expresses the entire requested fee in lamports. The RPC
        # encodes unset fields as null. An absent field is incomplete evidence.
        config = tx["transaction"]["message"].get("transactionConfig")
        if not isinstance(config, dict) or "priorityFee" not in config:
            return None
        amount = config["priorityFee"]
        if amount is None:
            return 0
        return amount if type(amount) is int and 0 <= amount <= tx["meta"]["fee"] else None
    if version != "legacy" and not (type(version) is int and version == 0):
        return None
    limit = price = None
    for ix in tx["transaction"]["message"]["instructions"]:
        if keys[ix["programIdIndex"]] != COMPUTE:
            continue
        raw = b58decode(ix["data"])
        if not raw:
            return None
        if raw[0] == 2 and len(raw) == 5 and limit is None:
            limit = min(1_400_000, int.from_bytes(raw[1:], "little"))
        elif raw[0] == 3 and len(raw) == 9 and price is None:
            price = int.from_bytes(raw[1:], "little")
        elif raw[0] not in (1, 4):
            return None
    if not price:
        return 0
    if limit is None:
        return None
    amount = (limit * price + 999_999) // 1_000_000
    return amount if amount <= tx["meta"]["fee"] else None


def fee_residual(tx, keys):
    """Independent conditional check. Precompiles can add chargeable signatures."""
    msg = tx["transaction"]["message"]
    version = tx.get("version")
    known = version == "legacy" or (type(version) is int and version in (0, 1))
    if not known or PRECOMPILES.intersection(keys):
        return None
    n = len(tx["transaction"]["signatures"])
    if not n or msg.get("header", {}).get("numRequiredSignatures") != n:
        return None
    residual = tx["meta"]["fee"] - n * LAMPORTS_PER_SIGNATURE
    return residual if residual >= 0 else None


def tip_transfers(tx, keys):
    """Only observed, committed transfers. The sender can be distinct from the fee payer."""
    if tx["meta"]["err"] is not None:
        return []
    top = tx["transaction"]["message"]["instructions"]
    inner = tx["meta"].get("innerInstructions")
    if inner is None:
        return None
    out = []
    for group in [top] + [g["instructions"] for g in inner]:
        for ix in group:
            if keys[ix["programIdIndex"]] != SYSTEM:
                continue
            raw = b58decode(ix["data"])
            if len(raw) < 12:
                continue
            tag, amount = struct.unpack_from("<IQ", raw)
            if tag not in (2, 11):
                continue
            dest = ix["accounts"][1 if tag == 2 else 2]
            if keys[dest] in JITO and amount:
                out.append((keys[ix["accounts"][0]], amount))
    return out


def evidence(tx, slot, sig, kind, users):
    """Return structural coverage only, keeping balances and addresses off the report."""
    if tx["slot"] != slot or tx["transaction"]["signatures"][0] != sig:
        raise ValueError("reference mismatch")
    keys = accounts(tx)
    meta = tx["meta"]
    err = meta["err"] is not None
    if err != (kind == "fail"):
        raise ValueError("outcome mismatch")
    fee = meta["fee"]
    if type(fee) is not int or fee < 0:
        raise ValueError("invalid fee")
    pre, post = meta["preBalances"], meta["postBalances"]
    if len(pre) != len(keys) or len(post) != len(keys):
        raise ValueError("missing balances")
    priority_part = priority(tx, keys)
    tips = tip_transfers(tx, keys)
    out = Counter(dict(verified=1, nonzero_fee=int(fee > 0),
                       known_priority_component=int(priority_part is not None),
                       nonzero_priority_component=int(bool(priority_part))))
    if type(tx.get("version")) is int and tx["version"] == 1:
        out["v1_transactions"] = 1
        out["v1_priority_available"] = int(priority_part is not None)
    residual = fee_residual(tx, keys)
    out["conditional_fee_residual_available"] = int(residual is not None)
    if residual is not None and priority_part is not None:
        out["priority_cross_checks"] = 1
        out["priority_disagreements"] = int(residual != priority_part)
    if err:
        out["failed_payer_delta_equals_negative_fee"] = int(post[0] - pre[0] == -fee)
    else:
        out["single_event_user_is_payer"] = int(users == {keys[0]})
        out["multiple_event_users"] = int(len(users) > 1)
        out["payer_not_event_user"] = int(keys[0] not in users)
        out["event_users_have_balance_entries"] = int(bool(users) and users.issubset(keys))
        signed = keys[:len(tx["transaction"]["signatures"])]
        out["single_event_user_signed"] = int(len(users) == 1 and users.issubset(signed))
        out["observed_jito_transfer"] = int(bool(tips))
        out["observed_transfer_from_nonpayer"] = int(any(x[0] != keys[0] for x in tips or ()))
        out["missing_inner_metadata"] = int(tips is None)
        out["wsol_or_other_token_balance_metadata"] = int(bool(
            meta.get("preTokenBalances") or meta.get("postTokenBalances")))
    return out


def sample(paths, n):
    """Keep the n smallest deterministic hashes per kind; memory bounded by 3n."""
    heaps = {k: [] for k in KINDS}
    selected = {k: {} for k in KINDS}
    for f in sorted(paths):
        with gzip.open(f, "rb") as fh:
            for line in fh:
                r = loads(line)
                k = r["k"]
                if k not in selected or r.get("live"):
                    continue
                sig = r["g"]
                heap, group = heaps[k], selected[k]
                if sig not in group:
                    h = int.from_bytes(hashlib.sha256(f"q000-cost-v1|{k}|{sig}".encode()).digest(), "big")
                    if len(heap) == n:
                        if h >= -heap[0][0]:
                            continue
                        _, old = heapq.heappop(heap)
                        del group[old]
                    heapq.heappush(heap, (-h, sig))
                    group[sig] = (r["s"], set())
                if "user" in r:
                    group[sig][1].add(r["user"])
    return selected


def history(client, address, targets, anchor, pages):
    """Look up known (signature, slot) pairs, sharing pages for the same address.

    A full page ending in the target slot can omit more transactions from
    that slot. A short reply only establishes that the target was not found
    in the returned history. Never infer an absence of fees.
    """
    if type(pages) is not int or not 1 <= pages <= 10:
        raise ValueError("expected 1–10 pages per address")
    ceiling, before = anchor
    results = {t: ("no_later_anchor", 0) for t in targets if t[1] >= ceiling}
    pending = set(targets) - results.keys()
    seen = {before}
    for page in range(1, pages + 1):
        if not pending:
            break
        try:
            replies = client.call("getSignaturesForAddress", [address, {
                "commitment": "finalized", "before": before, "limit": 1000}])
            if not isinstance(replies, list) or len(replies) > 1000:
                raise ValueError("invalid page")
            positions = {}
            for entry in replies:
                sig, slot = entry["signature"], entry["slot"]
                if (not isinstance(sig, str) or not sig or sig in seen or
                        type(slot) is not int or not 0 <= slot <= ceiling):
                    raise ValueError("duplicate signature or unordered history")
                positions[sig] = slot
                seen.add(sig)
                before, ceiling = sig, slot
        except Unavailable:
            problem = "unavailable"
        except (KeyError, TypeError, ValueError):
            problem = "malformed"
        else:
            for sig, slot in sorted(pending):
                if sig in positions:
                    status = "found" if positions[sig] == slot else "slot_mismatch"
                elif len(replies) < 1000 or ceiling < slot:
                    status = "missing"
                elif page == pages:
                    status = "page_exhausted"
                else:
                    continue
                results[sig, slot] = (status, page)
                pending.remove((sig, slot))
            continue
        results.update({t: (problem, page) for t in pending})
        break
    return results


def check_histories(client, groups, anchor, pages, report):
    """Keep payer and named-user strata separate even when the key is the same."""
    for address, targets in groups.items():
        results = history(client, address, targets, anchor, pages)
        for key, (status, page) in results.items():
            for kind, role in targets[key]:
                prefix = role + "_history_"
                counts = report[kind]
                counts[prefix + status] += 1
                if page > 1:
                    counts[prefix + "needed_pagination"] += 1
                if status == "found":
                    counts[prefix + "found_on_page_" + str(page)] += 1


def receipt_digest(tx):
    """Compare transaction-level evidence, keeping the addresses and amounts local."""
    meta = tx["meta"]
    keys = accounts(tx)
    fields = [tx["slot"], tx["transaction"]["signatures"], keys,
              meta["err"], meta["fee"], meta["preBalances"], meta["postBalances"],
              meta.get("preTokenBalances"), meta.get("postTokenBalances"),
              priority(tx, keys), tip_transfers(tx, keys)]
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).digest()


def compare_blocks(selected, direct, peer):
    """One lookup per sampled slot. Match the exact signature, never the first trade."""
    groups = defaultdict(list)
    results = {k:Counter() for k in KINDS}
    for k, records in selected.items():
        for sig, (slot, users) in records.items():
            groups[slot].append((k, sig, users))
    for slot, targets in sorted(groups.items()):
        try:
            block = peer.block(slot)
            if not block.get("blockhash") or not isinstance(block.get("transactions"), list):
                raise Unavailable("incomplete block")
            by_sig = defaultdict(list)
            for tx in block["transactions"]:
                by_sig[tx["transaction"]["signatures"][0]].append(tx)
        except (Unavailable, KeyError, IndexError, TypeError, AttributeError):
            for k, _, _ in targets:
                results[k]["block_unavailable"] += 1
            continue
        for k, sig, users in targets:
            counts = results[k]
            if len(by_sig[sig]) != 1:
                counts["missing_or_ambiguous_signature"] += 1
                continue
            try:
                tx = dict(by_sig[sig][0], slot=slot)
                evidence(tx, slot, sig, k, users)
                digest = receipt_digest(tx)
            except (Unavailable, KeyError, IndexError, TypeError, ValueError):
                counts["inconsistent_or_unparsed"] += 1
                continue
            counts["verified"] += 1
            if (k,sig) not in direct:
                counts["only_block_verified"] += 1
            elif direct[k,sig] == digest:
                counts["same_receipt"] += 1
            else:
                counts["receipt_disagreements"] += 1
    return dict(source=peer.peer, strata=results, requested_slots=len(groups), rpc_requests=peer.calls)


def probe(paths, n, client, history_pages=0, block_client=None):
    if type(history_pages) is not int or not 0 <= history_pages <= 10:
        raise ValueError("expected 0–10 pages per address")
    selected = sample(paths, n)
    anchor = max(((slot, sig) for group in selected.values()
                  for sig,(slot,_) in group.items()), default=None)
    report = {}
    direct = {}
    groups = defaultdict(lambda: defaultdict(list))
    for k, records in selected.items():
        counts = Counter(dict(sampled=len(records)))
        for sig, (slot, users) in sorted(records.items()):
            try:
                tx = client.call("getTransaction", [sig, {"encoding": "json", "commitment": "finalized",
                                                         "maxSupportedTransactionVersion": 1}])
                counts.update(evidence(tx, slot, sig, k, users))
                if block_client:
                    direct[k,sig] = receipt_digest(tx)
                if history_pages:
                    groups[accounts(tx)[0]][sig, slot].append((k, "payer"))
                    if len(users) == 1:
                        groups[next(iter(users))][sig, slot].append((k, "user"))
            except Unavailable:
                counts["unavailable"] += 1
            except (IndexError, KeyError, TypeError, ValueError):
                counts["inconsistent_or_unparsed"] += 1
        report[k] = counts
        print(f"{k}: {len(records)} attempted", file=sys.stderr, flush=True)
    if history_pages:
        check_histories(client, groups, anchor, history_pages, report)
    fingerprint = hashlib.sha256()
    for k in KINDS:
        for sig in sorted(selected[k]):
            fingerprint.update((k + "|" + sig + "\n").encode())
    return dict(source=client.peer, strata=report, method="q000-cost-v1",
                block_comparison=compare_blocks(selected, direct, block_client) if block_client else None,
                history_limit=1000 if history_pages else None, history_pages=history_pages,
                history_addresses=len(groups),
                sample_sha256=fingerprint.hexdigest(), base_fee_assumption=LAMPORTS_PER_SIGNATURE,
                tip_accounts_sha256=hashlib.sha256("\n".join(sorted(JITO)).encode()).hexdigest(),
                rpc_requests=client.calls)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--per-kind", type=int, default=60)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--history", action="store_const", dest="history_pages", const=1,
                      help="test one page per payer and single event user")
    mode.add_argument("--history-pages", type=int, choices=range(1, 11), dest="history_pages",
                      help="test up to this many 1,000-signature pages per address")
    ap.set_defaults(history_pages=0)
    ap.add_argument("--compare-blocks", action="store_true",
                    help="also verify each signature in a finalized block at the other endpoint")
    args = ap.parse_args()
    if not 1 <= args.per_kind <= 500:
        ap.error("choose 1–500 signatures per kind")
    start = time.monotonic()
    result = probe(args.files, args.per_kind,
                   Client("https://api.mainnet-beta.solana.com", interval=1.0), args.history_pages,
                   Client(interval=2.5) if args.compare_blocks else None)
    result["seconds"] = round(time.monotonic() - start, 2)
    print(json.dumps(result, indent=2, sort_keys=True))
