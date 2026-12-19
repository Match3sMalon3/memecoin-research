#!/usr/bin/env python3
"""Can public program histories locate failures missing from an already scored day?

Use later live trade signatures as cursors. Never use a missing signature
to start a search. Compare each affected slot with the full finalized block.
This optional diagnostic emits aggregates and does not write to the archive.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from q000_window_audit import archived_files, events
from q000_daily import MAINNET, verify_archive
import canonical
from public_rpc import Client, Unavailable
from q000_store import sha

PROGRAMS = {"c": canonical.E.PUMP, "a": canonical.E.AMM}
LOOKAHEAD = 16
PAGE_LIMIT = 3
RECEIPT_LIMIT = 60


def category(err):
    """Compare the outer error variant, never expose its arguments."""
    if isinstance(err, dict) and len(err) == 1:
        err = next(iter(err))
    if not isinstance(err, str) or not err:
        raise ValueError("missing error variant")
    return err


def anchors(slot, live):
    chosen = {}
    for s in range(slot + 1, slot + LOOKAHEAD + 1):
        for key, n in live.get(s, {}).items():
            k, sig = key[:2]
            if k in PROGRAMS and n and (k not in chosen or (s, sig) < chosen[k]):
                chosen[k] = (s, sig)
    return chosen


def history(client, kind, target, anchor, counts):
    """Return failures in the target slot. Require a complete lower boundary."""
    found = {}
    if anchor is None:
        counts["no_anchor"] += 1
        return found
    ceiling, before = anchor
    if not target < ceiling <= target + LOOKAHEAD:
        raise ValueError("expected a later live trade")
    seen = {before}
    for _ in range(PAGE_LIMIT):
        try:
            page = client.call("getSignaturesForAddress", [PROGRAMS[kind], {
                "before": before, "commitment": "finalized", "limit": 1000}])
            if not isinstance(page, list) or len(page) > 1000:
                raise ValueError("invalid history page")
            chunk = {}
            for row in page:
                s, sig, err = row["slot"], row["signature"], row["err"]
                if (type(s) is not int or not 0 <= s <= ceiling or not isinstance(sig, str)
                        or not sig or sig in seen or row.get("confirmationStatus") not in (None, "finalized")):
                    raise ValueError("unordered, duplicate or unfinalized entry")
                seen.add(sig)
                ceiling, before = s, sig
                if s == target and err is not None:
                    chunk[sig] = category(err)
        except Unavailable:
            counts["unavailable"] += 1
            break
        except (TypeError, ValueError, KeyError):
            counts["invalid_page"] += 1
            break
        found.update(chunk)
        counts.update(pages=1, read=len(page))
        if ceiling < target:
            counts["crossed"] += 1
            break
        if not page:
            counts["short"] += 1
            break
    else:
        counts["page_limit"] += 1
    return found


def charge(tx):
    meta = tx["meta"]
    payer = tx["transaction"]["message"]["accountKeys"][0]
    pre, post, fee = meta["preBalances"][0], meta["postBalances"][0], meta["fee"]
    if (not isinstance(payer, str) or not payer or
            any(type(v) is not int or v < 0 for v in (pre, post, fee))):
        raise ValueError("incomplete payer evidence")
    return category(meta["err"]), payer, pre - post, fee


def confirm(client, slot, sig, expected, counts):
    if counts["targets"] >= RECEIPT_LIMIT:
        counts["beyond_limit"] += 1
        return
    counts["targets"] += 1
    try:
        tx = client.call("getTransaction", [sig, {"encoding": "json",
                         "maxSupportedTransactionVersion": 1, "commitment": "finalized"}])
        if (tx["slot"] != slot or tx["transaction"]["signatures"][0] != sig
                or charge(tx) != expected):
            counts["disagreed"] += 1
            return
        counts["agreed"] += 1
        if expected[2] == expected[3] > 0:
            counts["positive_fee_equals_debit"] += 1
    except (Unavailable, ValueError, TypeError, KeyError, IndexError):
        counts["unavailable"] += 1


def reference(client, slot, live, recovery, expected):
    block = client.block(slot)
    ref = {}
    for row in canonical.block_rows(slot, block):
        if row["k"] != "fail":
            continue
        key, sig = canonical.identity(row), row["g"]
        if sig in ref:
            raise ValueError("duplicate reference failure")
        source = "live" if live.get(key) else "recovered" if recovery.get(key) else "absent"
        ref[sig] = (source, row["p"], charge(block["transactions"][row["pos"]]))
    matched = sum(source != "absent" for source, _, _ in ref.values())
    if [matched, len(ref)] != expected:
        raise ValueError("failure counts differ from the original block")
    return ref


def compare(client, targets, live, recovery):
    status, pages = Counter(), Counter()
    checks, discovery, receipts = Counter(), Counter(), Counter()
    for slot, expected in sorted(targets.items()):
        start = anchors(slot, live)
        histories = {k: history(client, k, slot, start.get(k), pages) for k in PROGRAMS}
        try:
            ref = reference(client, slot, live.get(slot, {}), recovery.get(slot, {}), expected)
        except Unavailable:
            status["reference_unavailable"] += 1
            continue
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            status["invalid_or_different_reference"] += 1
            continue
        status["checked"] += 1
        present = set().union(*histories.values())
        checks.update(history=len(present), reference=len(ref), extra=len(present - ref.keys()))
        for k, records in histories.items():
            wanted = {sig for sig, (_, kinds, _) in ref.items() if k in kinds}
            checks[k + "_reference"] += len(wanted)
            checks[k + "_exact"] += sum(records.get(sig) == ref[sig][2][0] for sig in wanted)
            checks[k + "_extra"] += len(records.keys() - wanted)
        for sig, (source, _, evidence) in sorted(ref.items()):
            discovery[source + "_known"] += 1
            if sig not in present:
                checks["missing"] += 1
            elif any(h[sig] != evidence[0] for h in histories.values() if sig in h):
                checks["changed_error"] += 1
            else:
                checks["exact"] += 1
                discovery[source + "_history_agreed"] += 1
                if source == "absent":
                    confirm(client, slot, sig, evidence, receipts)
    complete = (status["checked"] == len(targets) and pages["crossed"] == 2 * len(targets)
                and checks["exact"] == checks["reference"] and not checks["extra"]
                and all(checks[k + "_exact"] == checks[k + "_reference"] and not checks[k + "_extra"]
                        for k in PROGRAMS)
                and receipts["positive_fee_equals_debit"] == discovery["absent_known"])
    return dict(blocks=len(targets), status=status, history=pages, all_failures=checks,
                discovery=discovery, confirmed=receipts, complete=complete)


def audit(folder, day):
    info, report, members = verify_archive(folder, day)
    targets = {}
    for slot, block in report["per_block"].items():
        if isinstance(block, dict):
            matched, total = block.get("fail", [0, 0])
            if total > matched:
                targets[int(slot)] = [matched, total]
    original = report["random"]["fail"]
    if sum(n - m for m, n in targets.values()) != original["total"] - original["matched"]:
        raise ValueError("original deficits do not reconcile")
    client = Client(MAINNET, interval=2.5)
    live, recovery = {}, {}
    if targets:
        slots = {s + j for s in targets for j in range(LOOKAHEAD + 1)}
        minutes, batches = archived_files(folder, info, members, slots)
        live, _, _ = events(minutes, slots)
        recovery, _, _ = events(batches, set(targets))
    return dict(compare(client, targets, live, recovery), day=day, source=client.peer,
                audit_sha256=sha(folder / "audit" / f"{day}.json"), report_sha256=info["report_sha256"],
                requests=client.calls, wire_bytes=client.wire_bytes)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path, help="verified validation/YYYYMMDD.json")
    path = ap.parse_args().report
    if path.parent.name != "validation" or path.suffix != ".json":
        ap.error("expected validation/YYYYMMDD.json")
    result = audit(path.parent.parent, path.stem)
    print(json.dumps(result, indent=2, sort_keys=True))
    sys.exit(0 if result["complete"] else 1)
