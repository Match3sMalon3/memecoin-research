#!/usr/bin/env python3
"""Post-score diagnostic on a *finished test window*. Cannot produce or alter a daily score.

Read the existing random draw from a second RPC. Check both directions,
preserving slot, multiplicity, and fields omitted by the registered identities.
Only aggregate counts leave the process. Nothing here feeds back into recovery.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "recorder"))
import canonical
from public_rpc import Client, Unavailable
from q000_daily import corroborate_frame, verify_code
from q000_store import gzip, read, sha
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
                r = json.loads(line)
                s = r["s"]
                if s not in wanted or r.get("live"):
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


def measure(rows, live, recovered, details, truncated):
    need = Counter(canonical.identity(r) for r in rows)
    all_rows = live + recovered
    matched = need & all_rows
    live_only = need & live
    missing_live = need - live
    same = Counter(map(exact, rows)) & details
    return dict(canonical=count(need), live_matched=count(live_only), matched=count(matched),
                added_matches=count(matched-live_only), still_missing=count(need-all_rows),
                extra=count(all_rows-need), payload_disagreements=count(matched)-count(same),
                missing_live_without_empty_or_truncation=count(missing_live) if live and not truncated
                else Counter())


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
    live, live_fields, trunc = events(included, wanted)
    recovered, rec_fields, _ = events(sorted((folder / "backfill").glob("bf3_*.jsonl.gz")), wanted)
    totals = defaultdict(Counter)
    blocks = Counter()
    anomalies = Counter()
    for s in sorted(wanted):
        reference = report["per_block"][str(s)]
        if not isinstance(reference, dict):
            blocks["reference_unavailable"] += 1
            continue
        try:
            rows = list(canonical.block_rows(s, client.block(s), anomalies))
        except Unavailable:
            blocks["second_read_unavailable"] += 1
            continue
        metrics = measure(rows, live[s], recovered[s], live_fields[s]+rec_fields[s], s in trunc)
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
    return dict(frame=frame, blocks=dict(blocks), counts=dict(totals), unknown=dict(anomalies),
                rpc_requests=client.calls, wire_bytes=client.wire_bytes)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path, help="path to the original validation/window_*.json")
    args = ap.parse_args()
    result = audit(args.report.parent.parent, read(args.report), Client(interval=2.5))
    result["report_sha256"] = sha(args.report)
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["blocks"].get("checked") != 300 or result["blocks"].get("reference_disagreement"):
        sys.exit(1)
