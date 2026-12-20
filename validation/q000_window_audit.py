#!/usr/bin/env python3
"""Post-score diagnostic on a completed window or an already verified UTC day.

Read the existing random draw from a second RPC. Check both directions,
preserving slot, multiplicity, and fields omitted by the registered identities.
Only aggregate counts leave the process. Nothing here feeds back into recovery.
"""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "recorder"))
import canonical
from public_rpc import Client, DEFAULT, Unavailable
from q000_daily import MAINNET, checked_indexes, corroborate_frame, verify_archive, verify_code
from q000_store import gzip, loads, read, sha
import validate_blocks as V

# The methods of obtaining these fields differ between logs and instructions.
TRANSPORT = {"pos", "r", "src", "live", "n", "ix", "p"}
VENUES = {canonical.E.PUMP, canonical.E.AMM}
INVOCATIONS = tuple(f"Program {program} invoke [" for program in VENUES)


def exact(row):
    data = {k:v for k,v in row.items() if k not in TRANSPORT}
    return (row["k"], hashlib.sha256(json.dumps(data, sort_keys=True).encode()).digest())


def events(paths, wanted, receipts=None):
    records = defaultdict(Counter)
    details = defaultdict(Counter)
    truncated = set()
    for f in paths:
        with gzip.open(f, "rb") as data:
            for line in data:
                s = loads(line)["s"]
                if s not in wanted:
                    continue
                # Some venue reserves exceed 64 bits. Decode selected rows
                # with the standard library to retain exact integer payloads.
                r = json.loads(line)
                if r.get("live"):
                    continue
                if r["k"] == "trunc":
                    truncated.add(s)
                    continue
                key = canonical.identity(r)
                records[s][key] += 1
                if receipts is not None and key[0] in V.KINDS:
                    receipts.setdefault(s, {}).setdefault(key, []).append(r.get("r"))
                details[s][exact(r)] += 1
    return records, details, truncated


def availability(rows, receipts, recovered, block_time):
    """Partition gated reference events by first available, same-slot evidence.

    A block timestamp is a whole-second estimate. Its difference from a local
    receipt includes both clock error and processing time.
    Repairs never inherit a receipt time. An excess copy earns no credit.
    """
    need = Counter(canonical.identity(r) for r in rows if r["k"] in V.KINDS)
    result = defaultdict(Counter)
    for key, n in need.items():
        counts = result[key[0]]
        sightings = receipts.get(key, ())
        times = sorted(t for t in sightings if type(t) is int and t > 0)[:n]
        for t in times:
            if type(block_time) is not int or block_time <= 0:
                counts["no_block_time"] += 1
                continue
            delta = t - 1000 * block_time
            if delta < 0:
                counts["before_block_clock"] += 1
            elif delta <= 5000:
                counts["zero_to_5s"] += 1
            elif delta <= 15000:
                counts["over_5_to_15s"] += 1
            elif delta <= 60000:
                counts["over_15_to_60s"] += 1
            else:
                counts["over_60s"] += 1
        observed = min(n, len(sightings))
        if observed > len(times):
            counts["no_receipt_time"] += observed - len(times)
        added = min(n - observed, recovered.get(key, 0))
        if added:
            counts["recovery_only"] += added
        if observed + added < n:
            counts["missing"] += n - observed - added
    return result


def count(counter):
    by_kind = Counter()
    for key, n in counter.items():
        by_kind[key[0]] += n
    return by_kind


def visibility(rows, receipts, block_time):
    """Compare two hypothetical views of one slot with the final trades.

    Each curve mint and PumpSwap pool is a separate group. Account for
    live-only groups and substitutions even when the row counts agree.
    File readers here wait for the next UTC minute and assume zero
    additional delay. Actual file publication times are unknown.
    """
    need = defaultdict(Counter)
    live = defaultdict(list)
    for row in rows:
        if row["k"] in ("c", "a"):
            key = canonical.identity(row)
            need[key[0], key[2]][key] += 1  # venue and mint or pool
    for key, stamps in receipts.items():
        if key[0] in ("c", "a"):
            live[key[0], key[2]].extend((key, t) for t in stamps)
    result = defaultdict(Counter)
    summary = result["summary"]
    for market in need.keys() | live.keys():
        expected, seen = need[market], live[market]
        n = sum(expected.values())
        summary["reference_groups" if n else "live_only_groups"] += 1
        summary["reference_trades"] += n
        if type(block_time) is not int or block_time <= 0:
            reason = "no_block_time"
        elif any(type(t) is not int or t <= 0 for _, t in seen):
            reason = "invalid_receipt"
        elif any(t < block_time * 1000 for _, t in seen):
            reason = "before_block_clock"
        else:
            reason = None
        if reason:
            summary[reason] += 1
            summary["excluded_reference_groups" if n else "excluded_live_only_groups"] += 1
            summary["excluded_reference_trades"] += n
            continue
        if n > 1:
            summary["timed_multiple_groups"] += 1
        for seconds in (5, 15, 60):
            cutoff = (block_time + seconds) * 1000
            # t <= cutoff for direct receipt. For minute files, the
            # largest admissible t is just before the last boundary.
            for policy, last in (("receipt", cutoff), ("minute", cutoff // 60_000 * 60_000 - 1)):
                counts = result[f"{policy}_{seconds}s"]
                available = Counter(key for key, t in seen if t <= last)
                missing = sum((expected - available).values())
                extra = sum((available - expected).values())
                counts["matched_trades"] += n - missing
                counts["missing_trades"] += missing
                counts["extra_trades"] += extra
                if not n:
                    counts["visible_live_only_groups"] += bool(available)
                elif missing and extra:
                    counts["both"] += 1
                    counts["equal_count_different_events"] += missing == extra
                elif missing or extra:
                    counts["missing_only" if missing else "extra_only"] += 1
                else:
                    counts["exact"] += 1
                    counts["exact_multiple_groups"] += n > 1
    return result


def receipt_order(rows, receipts):
    """Within one slot and asset, compare distinct transaction positions to live milliseconds.

    One transaction can emit several events for a pool. Count its position
    once. A pair with an untimed leg stays in the denominator. Never infer
    a receipt order from the ledger or a repair.
    """
    groups = defaultdict(dict)
    for row in rows:
        kind = row["k"]
        if kind not in ("c", "a"):
            continue
        asset = row["mint"] if kind == "c" else row["pool"]
        group = groups[kind, row["s"], asset]
        position = row["pos"]
        first = group.setdefault(position, None)
        for t in receipts.get(canonical.identity(row), ()):
            if type(t) is int and t > 0 and (first is None or t < first):
                first = group[position] = t
    result = defaultdict(Counter)
    for (kind, _, _), group in groups.items():
        if len(group) < 2:
            continue
        counts = result[kind]
        counts["groups"] += 1
        for left, right in combinations(sorted(group), 2):
            a, b = group[left], group[right]
            counts["pairs"] += 1
            if a is None or b is None:
                counts["untimed"] += 1
            elif a == b:
                counts["tied"] += 1
            elif a < b:
                counts["ordered"] += 1
            else:
                counts["inverted"] += 1
    return result


def failure_evidence(keys, message, meta):
    """Describe one finalized failure already selected by the registered account filter.

    An address can be supplied to a router which fails before calling a
    venue. No category establishes the trader, side, asset or trade intent.
    """
    out = Counter(failures=1)
    fee = meta.get("fee")
    pre, post = meta.get("preBalances"), meta.get("postBalances")
    if type(fee) is int and fee >= 0:
        out["fee_known"] += 1
        if fee:
            out["fee_nonzero"] += 1
        if (isinstance(pre, list) and isinstance(post, list) and len(pre) == len(post) == len(keys)
                and pre and type(pre[0]) is int and type(post[0]) is int):
            out["payer_checked"] += 1
            if pre[0] - post[0] == fee:
                out["payer_debit_equals_network_fee"] += 1

    def targets(instructions):
        if not isinstance(instructions, list):
            return None
        seen = False
        for ix in instructions:
            index = ix.get("programIdIndex") if isinstance(ix, dict) else None
            if type(index) is not int or not 0 <= index < len(keys) or not isinstance(keys[index], str):
                return None
            seen |= keys[index] in VENUES
        return seen

    outer = targets(message.get("instructions"))
    groups = meta.get("innerInstructions")
    inner = ([targets(g.get("instructions")) if isinstance(g, dict) else None for g in groups]
             if isinstance(groups, list) else [None])
    logs = meta.get("logMessages")
    usable = isinstance(logs, list) and all(isinstance(line, str) for line in logs)
    invoked = usable and any(line.startswith(INVOCATIONS) for line in logs)
    truncated = usable and any(line.startswith("Log truncated") for line in logs)
    if invoked or True in inner:
        out["invocation_evidence"] += 1
    elif outer is None or None in inner or not usable or truncated:
        out["indeterminate"] += 1
    elif outer:
        out["planned_only"] += 1
    else:
        out["account_reference_only"] += 1
    return out


def failed_transactions(rows, transactions):
    result = Counter()
    for row in rows:
        if row["k"] == "fail":
            tx = transactions[row["pos"]]
            result.update(failure_evidence(canonical.accounts(tx), tx["transaction"]["message"], tx["meta"]))
    return result


def failure_delivery(rows, transactions, live, recovered):
    """Partition finalized failures by same-slot delivery, including fee-only errors.

    compare() has already rejected duplicate transaction signatures. A
    recovered duplicate cannot take precedence over a live observation.
    """
    groups = defaultdict(Counter)
    for row in rows:
        if row["k"] != "fail":
            continue
        key = canonical.identity(row)
        source = "live" if live.get(key) else "recovery_only" if recovered.get(key) else "missing"
        counts = groups[source]
        counts["failures"] += 1
        tx = transactions[row["pos"]]
        meta = tx["meta"]
        if "logMessages" not in meta:
            counts["logs_unspecified"] += 1
        elif meta["logMessages"] is None:
            counts["logs_null"] += 1
        if meta.get("err") != "MaxLoadedAccountsDataSizeExceeded":
            continue
        counts["account_data_limit"] += 1
        units = meta.get("computeUnitsConsumed")
        if (type(units) is int and units == 0 and meta.get("logMessages", []) is None
                and meta.get("innerInstructions", []) is None):
            counts["limit_no_execution_details"] += 1
            evidence = failure_evidence(canonical.accounts(tx), tx["transaction"]["message"], meta)
            if evidence["fee_nonzero"] and evidence["payer_debit_equals_network_fee"]:
                counts["limit_no_execution_debit_verified"] += 1
    return groups


def measure(rows, live, recovered, details, truncated, signatures=None):
    need = Counter(canonical.identity(r) for r in rows)
    all_rows = live + recovered
    matched = need & all_rows
    live_only = need & live
    missing_live = need - live
    same = Counter(map(exact, rows)) & details
    extras = all_rows - need
    result = dict(canonical=count(need), live_matched=count(live_only), matched=count(matched),
                  added_matches=count(matched-live_only), still_missing=count(need-all_rows),
                  extra=count(extras), payload_disagreements=count(matched)-count(same),
                  missing_live_without_empty_or_truncation=count(missing_live) if live and not truncated
                  else Counter())
    if signatures is not None:
        for key, n in extras.items():
            kind, sig = key[:2]
            if sig not in signatures:
                # No copy of this signature occurs in this finalized slot.
                for source, saved in (("live", live), ("recovered", recovered)):
                    if saved[key]:
                        result.setdefault(f"absent_{source}_signature", Counter())[kind] += saved[key]
            else:
                reason = "duplicate_identity" if need[key] else "different_event"
                result.setdefault(reason, Counter())[kind] += n
    return result


def audit(folder, report, client):
    verify_code()
    label = report["label"]
    if (label != "window_%d_%d" % tuple(report["window"]) or
            report["tool"] != V.VERSION or len(report["per_block"]) != 300):
        raise ValueError("expected a completed 300-block test window")
    if V.summarise(report["per_block"], label + "-boot") != report["random"]:
        raise ValueError("sample counts do not reproduce the window report")
    frame = corroborate_frame(report, client)
    wanted = {int(s) for s in report["per_block"]}
    included = []
    for path in V.files_for(str(folder), *report["window"]):
        f = Path(path)
        idx = read(folder / "index" / (f.name[5:18] + ".json"))
        if idx["hi"] < min(wanted) or idx["lo"] > max(wanted):
            continue
        if sha(f) != idx["sha256"]:
            raise ValueError("changed minute")
        included.append(f)
    batches = sorted((folder / "backfill").glob("bf3_*.jsonl.gz"))
    return compare(report, client, frame, included, batches)


def archived_files(folder, info, members, slots):
    """Use only the verified inventory. Later repairs must be invisible.

    Check the original day index digest before relying on its slot bounds.
    Adjacent minutes have no archived index digest, so always read them.
    """
    live, batches = [], []
    indexes = checked_indexes(folder, info, members)
    wanted = sorted(slots)
    for name in sorted(members):
        path = folder / name
        if name.startswith("backfill/"):
            batches.append(path)
        elif name in indexes:
            lo, hi = indexes[name]
            i = bisect_left(wanted, lo)
            if i < len(wanted) and wanted[i] <= hi:
                live.append(path)
        else:
            live.append(path)
    return live, batches


def audit_day(folder, day):
    """Never sample a new slot or run recovery or validation here."""
    info, report, members = verify_archive(folder, day)
    endpoints = {urlsplit(url).hostname: url for url in (MAINNET, DEFAULT)}
    if {info.get("reader"), info["frame"]["peer"]} != set(endpoints):
        raise ValueError("missing independent endpoint evidence")
    reader = info.get("block_reader", info["reader"])
    if reader not in endpoints:
        raise ValueError("unexpected full-block reader")
    peer = next(host for host in endpoints if host != reader)
    client = Client(endpoints[peer], interval=2.5)
    live, batches = archived_files(folder, info, members, map(int, report["per_block"]))
    result = compare(report, client, info["frame"], live, batches)
    return dict(result, report_sha256=info["report_sha256"], inventory_sha256=info["inventory_sha256"],
                day=day, reader=reader)


def compare(report, client, frame, included, batches):
    wanted = {int(s) for s in report["per_block"]}
    receipts = {}
    live, live_fields, trunc = events(included, wanted, receipts)
    recovered, rec_fields, _ = events(batches, wanted)
    totals = defaultdict(Counter)
    timing = defaultdict(Counter)
    views = defaultdict(Counter)
    order = defaultdict(Counter)
    failures = Counter()
    delivery = defaultdict(Counter)
    differences = defaultdict(Counter)
    blocks = Counter()
    anomalies = Counter()
    for s in sorted(wanted):
        reference = report["per_block"][str(s)]
        if not isinstance(reference, dict):
            blocks["reference_unavailable"] += 1
            continue
        try:
            block = client.block(s)
            rows = list(canonical.block_rows(s, block, anomalies))
            signatures = {tx["transaction"]["signatures"][0] for tx in block["transactions"]}
            if len(signatures) != len(block["transactions"]):
                raise Unavailable("duplicated transaction signature")
        except (Unavailable, AttributeError, KeyError, IndexError, TypeError, ValueError):
            blocks["second_read_unavailable"] += 1
            continue
        metrics = measure(rows, live[s], recovered[s], live_fields[s]+rec_fields[s], s in trunc,
                          signatures)
        observed = availability(rows, receipts.get(s, {}), recovered[s], block.get("blockTime"))
        for kind, buckets in observed.items():
            timing[kind].update(buckets)
        for key, counts in visibility(rows, receipts.get(s, {}), block.get("blockTime")).items():
            views[key].update(counts)
        for kind, counts in receipt_order(rows, receipts.get(s, {})).items():
            order[kind].update(counts)
        failures.update(failed_transactions(rows, block["transactions"]))
        for source, counts in failure_delivery(rows, block["transactions"], live[s], recovered[s]).items():
            delivery[source].update(counts)
        for key, by_kind in metrics.items():
            totals[key].update(by_kind)
            if by_kind:
                blocks[key] += 1
        blocks["checked"] += 1
        disagrees = False
        for k in V.KINDS:
            original, total = reference.get(k, (0, 0))
            matched = metrics["matched"][k]
            if metrics["canonical"][k] != total:
                differences[k]["changed_total_blocks"] += 1
            elif matched < original:
                differences[k]["fewer_same_slot_matches"] += original - matched
            elif matched > original:
                differences[k]["more_same_slot_matches"] += matched - original
            else:
                continue
            disagrees = True
        if disagrees:
            blocks["reference_disagreement"] += 1
    return dict(frame=frame, peer=client.peer, blocks=dict(blocks), counts=dict(totals),
                failure_delivery=dict(delivery), differences=dict(differences),
                availability=dict(timing), visibility=dict(views), receipt_order=dict(order),
                failed=dict(failures), unknown=dict(anomalies),
                rpc_requests=client.calls, wire_bytes=client.wire_bytes)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path, help="path to the original validation report")
    ap.add_argument("--verified-day", action="store_true", help="require a verified validation/YYYYMMDD.json")
    args = ap.parse_args()
    if args.verified_day:
        if args.report.parent.name != "validation" or args.report.suffix != ".json":
            ap.error("expected validation/YYYYMMDD.json")
        result = audit_day(args.report.parent.parent, args.report.stem)
    else:
        result = audit(args.report.parent.parent, read(args.report), Client(interval=2.5))
        result["report_sha256"] = sha(args.report)
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["blocks"].get("checked") != 300 or result["blocks"].get("reference_disagreement"):
        sys.exit(1)
