#!/usr/bin/env python3
"""Run the frozen Q000-C1 tools once per eligible UTC day and retain a separate audit.

A missing or partial day produces an explicit gap in audit/, not a plausible
looking score for just the time the websocket happened to be connected.
"""
import argparse
import calendar
import fcntl
from functools import cache
import hashlib
import os
import random
import shutil
import tempfile
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "recorder"))
sys.path.insert(0, str(ROOT / "validation"))
import validate_blocks as V
from q000_store import atomic, check_space, loads, read, sha, utc
from public_rpc import Client, DEFAULT, Unavailable
from q000_transport import MAINNET, check_frame, reader_url, saved_frame, subset

CYCLE_SHA = "75994e3e71168e196052921970b7b23de64413101408f986c49bb452948bd0b9"
SPEC_SHA = "f051a53333bb6c83c9d241f9b030ec575c560226fe16691eb0bdabba03bf07df"
FRAME_PAGE = 5_000


def verify_code(root=ROOT):
    cycle = root / "cycles/Q000-C1/cycle.json"
    if sha(cycle) != CYCLE_SHA:
        raise ValueError("registration differs from Q000-C1")
    spec = read(cycle)
    for name, expected in {**spec["analysis_code"], spec["spec"]: SPEC_SHA}.items():
        if sha(root / name) != expected:
            raise ValueError(f"registered input changed: {name}")


def bounds(day):
    if len(day) != 8 or not day.isdigit():
        raise ValueError("expected YYYYMMDD")
    begin = calendar.timegm(time.strptime(day, "%Y%m%d"))
    return begin, begin + 86400


def recovery_manifest(folder, members=None, *, through=None):
    """Check the full live ledger at intake, or its exact committed prefix later."""
    bf = folder / "backfill"
    digest = hashlib.sha256()
    named = set()
    for path in sorted((bf / "batches").glob("*.json")):
        if through is not None and digest.hexdigest() == through:
            break  # Later immutable batches were outside this day's input view.
        raw = path.read_bytes()
        meta = loads(raw)
        digest.update(raw)  # Empty batches attest to a check even without a recovery file.
        name = meta["file"]
        if name:
            if name != path.stem + ".jsonl.gz" or name in named or sha(bf / name) != meta["sha256"]:
                raise ValueError(f"bad recovered member: {path.stem}")
            named.add(name)
            if members is not None:
                members["backfill/" + name] = meta["sha256"]
    if through is not None:
        if digest.hexdigest() != through:
            raise ValueError("original recovery receipts missing or changed")
    elif named != {p.name for p in bf.glob("bf3_*.jsonl.gz")}:
        raise ValueError("uncommitted recovery output")
    return digest.hexdigest()


def check_recovery_history(folder, info, members):
    expected = info["recovery_manifest_sha256"]
    if not isinstance(expected, str) or len(expected) != 64:
        raise ValueError("invalid recovery manifest digest")
    recovered = {}
    recovery_manifest(folder, recovered, through=expected)
    if recovered != {k: v for k, v in members.items() if k.startswith("backfill/")}:
        raise ValueError("original recovery receipts disagree with the inventory")


def intake(folder, day, now, members=None):
    """Check the UTC frame *before* running the registered sampler."""
    start, end = bounds(day)
    if now < end + 1200:
        raise ValueError("day not yet settled")
    layout = read(folder / "layout.json")
    info = dict(day=day, window=[start, end], eligible=False)
    if layout["started"] > start:
        return dict(info, reason="recorder started after UTC midnight")
    for t in (start, end - 60):
        stamp = utc(t)
        marker = folder / "index" / f"{stamp}.json"
        if not marker.exists():
            return dict(info, reason=f"missing UTC boundary minute {stamp}")
        idx = read(marker)
        if not (t * 1000 <= idx["first_ms"] <= idx["last_ms"] < (t + 60) * 1000):
            return dict(info, reason=f"bad receipt times for {stamp}")
        if not all(idx["counts"].get(k, 0) for k in V.KINDS):
            return dict(info, reason=f"incomplete feeds at UTC boundary {stamp}")
    counts, anomalies = Counter(), Counter()
    digest = hashlib.sha256()
    minutes = size = 0
    for path in sorted((folder / "index").glob(f"{day}_????.json")):
        idx = read(path)
        member = folder / f"rec3_{path.stem}.jsonl.gz"
        if utc(idx["start"]) != path.stem or sha(member) != idx["sha256"]:
            raise ValueError(f"bad minute or digest: {path.stem}")
        if members is not None:
            members[member.name] = idx["sha256"]
        digest.update(path.read_bytes())
        counts.update(idx["counts"])
        anomalies.update(idx["anomalies"])
        size += idx["bytes"]
        minutes += 1
    if minutes != len(list(folder.glob(f"rec3_{day}_????.jsonl.gz"))):
        raise ValueError("unindexed live members")
    # A mid-day outage remains IN the sampled range. It must not cause
    # a difficult day to be removed from the evidence.
    bf = folder / "backfill"
    through = read(bf / "progress.json").get("through") if (bf / "progress.json").exists() else None
    return dict(info, eligible=True, received=dict(counts), anomalies=dict(anomalies),
                recorded_minutes=minutes, missing_minutes=1440-minutes, live_bytes=size,
                indexes_sha256=digest.hexdigest(), recovery_through=through,
                recovery_manifest_sha256=recovery_manifest(folder, members))


def verify_report(rep, day):
    """Rebuild the random stratum from the block-level evidence. Never trust a pass flag alone."""
    if (rep["tool"] != V.VERSION or rep["label"] != day or
            rep["window"] != list(bounds(day)) or rep["threshold"] != 0.99 or
            rep["min_blocks"] != 300 or not rep["recorder_versions"]):
        raise ValueError("unregistered day, tool, threshold or version")
    by_slot = {int(s): v for s, v in rep["per_block"].items()}
    if len(by_slot) != min(300, rep["produced_slots"]) or len(by_slot) != len(rep["per_block"]):
        raise ValueError("wrong sample size")
    lo, hi = rep["slot_range"]
    for slot, row in by_slot.items():
        if not lo <= slot <= hi:
            raise ValueError("slot outside daily frame")
        if isinstance(row, dict):
            for m, t in row.values():
                if type(m) is not int or type(t) is not int or not 0 <= m <= t:
                    raise ValueError("invalid matched/total count")
        elif row not in ("skipped", "unavailable", "error"):
            raise ValueError("unrecognised block status")
    sr = V.summarise(by_slot, f"{day}-boot")
    gate = sr["blocks_ok"] >= 300 and all(sr[k]["ci_low"] is not None and
                                         sr[k]["ci_low"] >= 0.99 for k in V.KINDS)
    if sr != rep["random"] or gate is not rep["passed"]:
        raise ValueError("recorded score disagrees with per-block evidence")
    rec = rep["reconnect"]
    reconnect_n = rec["blocks_ok"] + sum(rec["blocks_not_ok"].values())
    if not 0 <= reconnect_n <= 60 or rep["drops"] < 0 or (not rep["drops"] and reconnect_n):
        raise ValueError("invalid reconnect diagnostics")
    for k in V.KINDS:
        if not 0 <= rec[k]["matched"] <= rec[k]["total"]:
            raise ValueError("invalid reconnect counts")


def validation_endpoint(snapshot, scored):
    """Pin the public reader before starting. Keep the route on interruptions."""
    path = snapshot / "reader.json"
    if not path.exists():
        # Prior releases used blocks.py's mainnet default. A completed report
        # must never be regenerated merely to change or annotate its route.
        if scored:
            return MAINNET
        atomic(path, {"endpoint": DEFAULT})
    endpoint = read(path)["endpoint"]
    if endpoint not in (DEFAULT, MAINNET):
        raise ValueError("unexpected validation endpoint")
    return endpoint


def corroborate_frame(rep, client, preserved=None, *, fetch_page=None):
    """Check the sample against the other endpoint's finalized slots and block times.

    The official sampler uses receipt time. Record chain time separately so a
    delayed second feed or an incomplete getBlocks response cannot go unnoticed.
    """
    lo, hi = rep["slot_range"]
    slots = []
    # Keep requests small enough for a public endpoint even on a full day.
    # The reference reader independently asks for the complete range.
    fetch = client.produced if fetch_page is None else fetch_page
    for start in range(lo, hi + 1, FRAME_PAGE):
        end = min(start + FRAME_PAGE - 1, hi)
        page = fetch(start, end)
        if preserved is not None and page != subset(preserved, start, end):
            raise ValueError("peer disagrees with the full preserved slot list")
        slots.extend(page)
    if not slots:
        raise ValueError("empty finalized frame")
    expected = sorted(random.Random(rep["label"] + "-random").sample(slots, min(300, len(slots))))
    if len(slots) != rep["produced_slots"] or expected != sorted(map(int, rep["per_block"])):
        raise ValueError("second endpoint does not corroborate the sample frame")
    left, right = (client.call("getBlockTime", [s]) for s in (slots[0], slots[-1]))
    t0, t1 = rep["window"]
    if left > t0 + 60 or right < t1 - 60:
        raise ValueError("finalized slot frame omits the first or last minute")
    return dict(peer=client.peer, first_block_time=left, last_block_time=right,
                checked_produced_slots=len(slots), page_slots=FRAME_PAGE)


def corroborate(rep, reader=MAINNET, preserved=None):
    """Retry an unavailable peer, never the validator or a differing frame."""
    client = Client(MAINNET if reader == DEFAULT else DEFAULT)
    if client.peer == urlsplit(reader).hostname:
        raise ValueError("reader cannot corroborate its own frame")
    # Keep successful finalized pages for this call only. A timeout on the
    # last page must not force a new request for every earlier range.
    # Exceptions are never cached. A disagreement still fails immediately.
    fetch_page = cache(client.produced)
    for delay in (0, 90, 300):
        if delay:
            time.sleep(delay)
        try:
            return corroborate_frame(rep, client, preserved, fetch_page=fetch_page)
        except Unavailable:
            if delay == 300:
                raise


def summary(folder, day):
    results = folder / "q000_results.json"
    candidate = results.with_suffix(".candidate")
    subprocess.run([sys.executable, str(ROOT / "validation/q000_summary.py"),
                    str(folder), str(candidate)], check=True, stdout=subprocess.DEVNULL)
    result = read(candidate)
    run = result["consecutive_passing_days"] if result["latest_day"] == day else 0
    for entry in result["days"]:
        d = entry["day"]
        audit = read(folder / "audit" / f"{d}.json")
        f = folder / "validation" / f"{d}.json"
        if (audit.get("day") != d or not audit.get("eligible") or
                audit.get("report_sha256") != sha(f) or not audit.get("verified")):
            raise ValueError(f"missing or inconsistent companion evidence for {d}")
    os.replace(candidate, results)
    atomic(folder / "q000_status.json", dict(as_of=day, last_report=result["latest_day"],
           current_consecutive_days=run, summary_sha256=sha(results), updated=int(time.time())))


def check_view(folder, info, inventory, *, frozen=False):
    """Recheck a retry or an archived day without downloading another block."""
    if sha(inventory) != info["inventory_sha256"]:
        raise ValueError("input inventory changed")
    members = read(inventory)
    if frozen:
        paths = [*folder.glob("rec3_*.jsonl.gz"), *(folder / "backfill").glob("bf3_*.jsonl.gz")]
        if set(members) != {str(p.relative_to(folder)) for p in paths}:
            raise ValueError("snapshot file set changed")
    for name, digest in members.items():
        key = Path(name)
        if not (key.parent in (Path("."), Path("backfill")) and key.name.endswith(".jsonl.gz")):
            raise ValueError("unexpected input path")
        try:
            current = sha(folder / key)
        except FileNotFoundError as e:
            if not frozen and (folder / "audit" / "moves").is_dir():
                raise ValueError(f"missing member {name}; verify the complete archive at its destination") from e
            raise
        if current != digest:
            raise ValueError("recorded member changed")
    log = folder / "recorder_log.txt"
    with log.open("rb") as src:
        if hashlib.sha256(src.read(info["log_bytes"])).hexdigest() != info["log_sha256"]:
            raise ValueError("recorder log prefix changed")
        if frozen and src.read(1):
            raise ValueError("frozen log grew")
    return members


def checked_indexes(folder, info, members):
    """Verify the original minute indexes and sizes. Later indexes are outside this receipt."""
    digest = hashlib.sha256()
    result = {}
    for name in sorted(members):
        if not name.startswith(f"rec3_{info['day']}_"):
            continue
        stamp = name[5:18]
        raw = (folder / "index" / (stamp + ".json")).read_bytes()
        digest.update(raw)
        idx = loads(raw)
        if (utc(idx["start"]) != stamp or idx["sha256"] != members[name] or
                (folder / name).stat().st_size != idx["bytes"]):
            raise ValueError("minute index differs from its recorded member")
        result[name] = (idx["lo"], idx["hi"])
    if len(result) != info["recorded_minutes"] or digest.hexdigest() != info["indexes_sha256"]:
        raise ValueError("daily minute indexes changed")
    return result


def verify_archive(folder, day):
    """Audit an existing report against its source members, allowing later recording."""
    verify_code()
    bounds(day)
    info = read(folder / "audit" / f"{day}.json")
    report = folder / "validation" / f"{day}.json"
    if (info["day"] != day or not info.get("verified") or not info["eligible"] or
            sha(report) != info["report_sha256"]):
        raise ValueError("no verified report with this digest")
    rep = read(report)
    verify_report(rep, day)
    if "frame_sha256" in info:
        path = folder / "audit" / "frames" / f"{day}.json"
        if sha(path) != info["frame_sha256"]:
            raise ValueError("archived frame changed")
        frame = read(path)
        check_frame(frame, info)
        slots = subset(frame, *rep["slot_range"])
        expected = random.Random(day + "-random").sample(slots, min(300, len(slots)))
        if len(slots) != rep["produced_slots"] or sorted(expected) != sorted(map(int, rep["per_block"])):
            raise ValueError("sample disagrees with archived frame")
    members = check_view(folder, info, folder / "audit" / "inputs" / f"{day}.json")
    checked_indexes(folder, info, members)
    check_recovery_history(folder, info, members)
    return info, rep, members


def freeze_inputs(folder, day, now):
    """Link immutable files under the recovery lock. Release it before the slow RPC scan."""
    snapshot = folder / "daily_inputs" / day
    if snapshot.exists():
        info = read(snapshot / "intake.json")
        if info["day"] != day:
            raise ValueError("incorrect snapshot date")
        if info["eligible"]:
            check_view(snapshot, info, snapshot / "members.json", frozen=True)
        return snapshot
    snapshot.parent.mkdir(exist_ok=True)
    with (folder / "recovery.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        members = {}
        info = intake(folder, day, now, members)
        with tempfile.TemporaryDirectory(dir=snapshot.parent) as td:
            staged = Path(td) / day
            staged.mkdir()
            if info["eligible"]:
                # Match the frozen reader's full file selection, including edge minutes.
                for member in V.files_for(str(folder), *bounds(day)):
                    path = Path(member)
                    if path.name not in members:
                        idx = read(folder / "index" / (path.name[5:18] + ".json"))
                        if sha(path) != idx["sha256"]:
                            raise ValueError("adjacent minute changed")
                        members[path.name] = idx["sha256"]
                    os.link(path, staged / path.name)
                (staged / "backfill").mkdir()
                for f in (folder / "backfill").glob("bf3_*.jsonl.gz"):
                    os.link(f, staged / "backfill" / f.name)
                shutil.copyfile(folder / "recorder_log.txt", staged / "recorder_log.txt")
                info["log_sha256"] = sha(staged / "recorder_log.txt")
                info["log_bytes"] = (staged / "recorder_log.txt").stat().st_size
                atomic(staged / "members.json", members)
                info["inventory_sha256"] = sha(staged / "members.json")
            atomic(staged / "intake.json", info)
            os.replace(staged, snapshot)
    return snapshot


def daily(folder, day, now, frame_path=None):
    verify_code()
    start, end = bounds(day)
    if now < end + 1200:
        raise ValueError("day not yet settled")
    check_space(folder)
    marker = folder / "audit" / f"{day}.json"
    report = folder / "validation" / f"{day}.json"
    with (folder / "daily.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if marker.exists():
            info = read(marker)
            if not info["eligible"]:
                if report.exists():
                    raise ValueError("unexpected score on an ineligible day")
                summary(folder, day)
                print(info["reason"])
                return
            if info.get("verified"):
                if info["report_sha256"] != sha(report):
                    raise ValueError("daily report changed after publication")
                summary(folder, day)
                print("already verified; original report retained")
                return
            intake_file = folder / "daily_inputs" / day / "intake.json"
            if not intake_file.exists() or read(intake_file) != info:
                raise ValueError("original intake is missing or changed")
        elif report.exists():
            raise ValueError("refusing a daily report without its intake evidence")

        # Retain the exact input view on interrupted validation, including on RPC failure.
        snapshot = freeze_inputs(folder, day, now)
        info = read(snapshot / "intake.json")
        atomic(marker, info)
        if not info["eligible"]:
            print(info["reason"])
        else:
            pending = snapshot / "validation" / f"{day}.json"
            scored = pending.exists() or report.exists()
            reader = validation_endpoint(snapshot, scored)
            preserved, transport = saved_frame(folder, snapshot, info, frame_path, scored)
            if not scored:
                source = urlsplit(reader).hostname
                print(f"{day} registered validator: slots {source}, blocks "
                      f"{transport.get('block_reader', source)}", flush=True)
                with reader_url(reader, preserved) as url:
                    env = dict(os.environ, SOLANA_RPC_HTTP=url)
                    if preserved is not None:
                        env["no_proxy"] = "127.0.0.1"
                    subprocess.run([sys.executable, str(ROOT / "validation/validate_blocks.py"),
                                    str(snapshot), "--day", day], check=True, env=env)
            result = report if report.exists() else pending
            rep = read(result)
            verify_report(rep, day)
            frame = corroborate(rep, reader, preserved)
            info.update(transport, verified=True, reader=urlsplit(reader).hostname, frame=frame,
                        report_sha256=sha(result), verified_at=int(time.time()))
            archived = folder / "audit" / "inputs" / f"{day}.json"
            archived.parent.mkdir(exist_ok=True)
            if not archived.exists():
                os.link(snapshot / "members.json", archived)
            if sha(archived) != info["inventory_sha256"]:
                raise ValueError("conflicting archived inventory")
            if not report.exists():
                report.parent.mkdir(exist_ok=True)
                os.replace(pending, report)
            atomic(marker, info)
        summary(folder, day)
        # Only the temporary hard links and log copy are removed. Source members stay intact.
        shutil.rmtree(snapshot)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    ap.add_argument("--day", default=yesterday.strftime("%Y%m%d"))
    ap.add_argument("--verify-only", action="store_true", help="recheck a published day locally")
    ap.add_argument("--saved-frame", type=Path,
                    help="delayed run only: original full finalized range, captured before pruning")
    args = ap.parse_args()
    if args.verify_only and args.saved_frame:
        ap.error("verification never attaches a frame")
    if args.verify_only:
        verify_archive(args.folder, args.day)
        print(args.day, "members, indexes, recovery receipts, log prefix and report agree with the audit")
    else:
        daily(args.folder, args.day, time.time(), args.saved_frame)
