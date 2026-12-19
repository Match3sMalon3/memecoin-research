#!/usr/bin/env python3
"""Read-only operating snapshot. Reads summaries and indexes, never trade outcomes."""
import argparse
from collections import Counter
import calendar
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "recorder"))
from q000_store import RESERVE, read, sha


def timestamp(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="seconds")


def minute(s):
    return calendar.timegm(time.strptime(s, "%Y%m%d_%H%M"))


def moved_members(root, indexed, issues):
    """Account for an explicit local archive. A receipt never substitutes for a file in validation."""
    moved = set()
    for path in sorted((root / "audit" / "moves").glob("*.json")):
        try:
            day = path.name[:8]
            if not day.isdigit() or len(day) != 8:
                raise ValueError("invalid day")
            receipt = read(path)
            info = read(root / "audit" / f"{day}.json")
            inventory = root / "audit" / "inputs" / f"{day}.json"
            report = root / "validation" / f"{day}.json"
            if (receipt["version"] != 1 or receipt["day"] != day or info["day"] != day or
                    not info["eligible"] or not info["verified"] or
                    receipt["inventory_sha256"] != info["inventory_sha256"] or
                    receipt["report_sha256"] != info["report_sha256"] or
                    sha(inventory) != info["inventory_sha256"] or sha(report) != info["report_sha256"]):
                raise ValueError("unverified day")
            members = read(inventory)
            files = receipt["members"]
            if not isinstance(files, dict) or not files or any(
                    not name.startswith(f"rec3_{day}_") or name in moved or
                    members[name] != digest or indexed[name]["sha256"] != digest
                    for name, digest in files.items()):
                raise ValueError("invalid move list")
            moved.update(files)
        except (KeyError, TypeError, OSError, ValueError):
            issues.append(f"unverified archive receipt: {path.name}")
    return moved


def snapshot(root, now):
    """Pass streaks are as-of verified reports only. Never roll a stale pass forward."""
    root = Path(root)
    layout = read(root / "layout.json")
    started = layout["started"]
    status = read(root / "status.json") if (root / "status.json").exists() else {}
    issues = []
    feed = {}
    for k in ("c", "a"):
        last = max((t for name,t in status.get("last_message", {}).items()
                    if name.endswith("/" + k)), default=None)
        feed[k] = None if last is None else round(now-last)
        if last is None or now-last > 120 or last > now + 5:
            issues.append(f"{k} stream has no current heartbeat")
    counts, anomalies = Counter(), Counter()
    paths = sorted((root / "index").glob("????????_????.json"))
    # Average over elapsed time, including gaps. Count all completed recovery
    # files in the rate so a backlog cannot look like extra storage headroom.
    indexed = {}
    for f in paths:
        info = read(f)
        indexed[f"rec3_{f.stem}.jsonl.gz"] = {"bytes": info["bytes"], "sha256": info["sha256"]}
        counts.update(info["counts"])
        anomalies.update(info["anomalies"])
    local = {}
    for path in root.glob("rec3_*.jsonl.gz*"):
        try:
            local[path.name] = path.stat().st_size
        except FileNotFoundError:
            pass  # an active .part may be sealed during inspection
    live = sum(local.values())
    absent = indexed.keys() - local.keys()
    moved = absent & moved_members(root, indexed, issues)
    if absent - moved:
        issues.append(f"{len(absent - moved)} indexed minutes missing without an archive receipt")
    # Use bytes recorded over the entire period. A move changes free space,
    # not the historical rate. Never count a local copy twice.
    historical = live + sum(indexed[name]["bytes"] for name in absent)
    bf = root / "backfill"
    recovered = sum(f.stat().st_size for f in bf.glob("bf3_*.jsonl.gz*") if f.is_file())
    progress = read(bf / "progress.json") if (bf / "progress.json").exists() else {}
    through = progress.get("through")
    lag = int((now - (minute(through)+60 if through else started)) / 60)
    if lag > 90:
        issues.append("recovery is more than 90 minutes behind")
    last = paths[-1].stem if paths else None
    if now - (minute(last)+60 if last else started) > 120:
        issues.append("no recently sealed minute")
    free = shutil.disk_usage(root).free
    elapsed = now - started
    rate = (historical + recovered) * 86400 / elapsed if elapsed >= 600 and historical > 0 else None
    remaining = max(0, free - RESERVE) / rate if rate else None
    if free <= RESERVE:
        issues.append("storage reserve reached")
    elif remaining is not None and remaining < 1:
        issues.append("less than one day of storage projected")
    status_file = root / "q000_status.json"
    verdict = read(status_file) if status_file.exists() else {}
    if verdict and verdict["summary_sha256"] != sha(root / "q000_results.json"):
        issues.append("daily summary digest mismatch")
        verdict = {}
    # Allow the 02:30 UTC service up to its 6h timeout to finish.
    expected = (int(now) - 8*3600 - 1800) // 86400 * 86400 - 86400
    if started < expected + 86400 and (verdict.get("as_of") or "") < time.strftime("%Y%m%d", time.gmtime(expected)):
        issues.append("daily audit overdue")
        verdict = {}
    return dict(as_of_utc=timestamp(now), started_utc=timestamp(started),
                recorder=status.get("version"), stream_age_seconds=feed, latest_sealed=last,
                sealed_minutes=len(paths), live_rows=dict(counts), anomalies=dict(anomalies),
                recovery=dict(through=through, age_minutes=lag, produced=progress.get("produced"),
                              fetched=progress.get("checked"), added=progress.get("added", {})),
                storage=dict(free_bytes=free, reserve_bytes=RESERVE, live_bytes=live,
                             moved_minutes=len(moved), missing_minutes=len(absent - moved),
                             moved_bytes=sum(indexed[name]["bytes"] for name in moved),
                             recovered_bytes=recovered, bytes_per_day=round(rate) if rate else None,
                             estimated_days_left=round(remaining, 2) if remaining is not None else None),
                gate=dict(audited_through=verdict.get("as_of"), latest_report=verdict.get("last_report"),
                          consecutive_days=verdict.get("current_consecutive_days", 0), required_days=7),
                issues=issues)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    status = snapshot(parser.parse_args().folder, time.time())
    print(json.dumps(status, indent=2, sort_keys=True))
    sys.exit(1 if status["issues"] else 0)
