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
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "recorder"))
import canonical
from public_rpc import Client, DEFAULT, Unavailable
from q000_daily import MAINNET, corroborate_frame, verify_archive, verify_code
from q000_store import gzip, loads, read, sha
import validate_blocks as V

# The methods of obtaining these fields differ between logs and instructions.
TRANSPORT = {"pos", "r", "src", "live", "n", "ix", "p"}


def exact(row):
    data = {k:v for k,v in row.items() if k not in TRANSPORT}
    return (row["k"], hashlib.sha256(json.dumps(data, sort_keys=True).encode()).digest())


def events(paths, wanted):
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
                records[s][canonical.identity(r)] += 1
                details[s][exact(r)] += 1
    return records, details, truncated


def count(counter):
    by_kind = Counter()
    for key, n in counter.items():
        by_kind[key[0]] += n
    return by_kind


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
    digest = hashlib.sha256()
    wanted = sorted(slots)
    for name in sorted(members):
        path = folder / name
        if name.startswith("backfill/"):
            batches.append(path)
        elif name.startswith("rec3_" + info["day"] + "_"):
            raw = (folder / "index" / (name[5:18] + ".json")).read_bytes()
            digest.update(raw)
            idx = loads(raw)
            i = bisect_left(wanted, idx["lo"])
            if i < len(wanted) and wanted[i] <= idx["hi"]:
                live.append(path)
        else:
            live.append(path)
    if digest.hexdigest() != info["indexes_sha256"]:
        raise ValueError("daily minute indexes changed")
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
    live, live_fields, trunc = events(included, wanted)
    recovered, rec_fields, _ = events(batches, wanted)
    totals = defaultdict(Counter)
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
        for key, by_kind in metrics.items():
            totals[key].update(by_kind)
            if by_kind:
                blocks[key] += 1
        blocks["checked"] += 1
        for k in V.KINDS:
            result = [metrics["matched"][k], metrics["canonical"][k]]
            if result != list(reference.get(k, (0,0))):
                blocks["reference_disagreement"] += 1
                break
    return dict(frame=frame, peer=client.peer, blocks=dict(blocks), counts=dict(totals), unknown=dict(anomalies),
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
