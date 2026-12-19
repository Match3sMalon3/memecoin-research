"""Bounded, crash-restartable recovery for the indexed recorder.

A socket on each program must bracket a slot. Fetch the finalized block if either
witness is absent or any logs are truncated. Subtract live identities including
multiplicity, across chunk boundaries. Never consult the validator's sample.
"""
import argparse
import fcntl
import os
import sys
import time
from collections import Counter
from pathlib import Path

from canonical import block_rows, identity, missing
from public_rpc import Client, Unavailable
from q000_store import (DISK_EXIT, LowSpace, atomic, check_space, dumps, gzip,
                        loads, read, sha, utc)

VERSION = "recover_minutes v1"
BATCH = 48
MAX_SPAN = 512


def candidates(slots, indexes):
    witnesses = {key: set() for key in ("c", "a", "trunc")}
    for idx in indexes:
        for kind, seen in witnesses.items():
            seen.update(idx[kind])
    return [s for s in slots if s in witnesses["trunc"] or
            s not in witnesses["c"] or s not in witnesses["a"]]


def live_ids(folder, indexes, slots):
    have = Counter()
    if not slots:
        return have
    lo, hi = min(slots), max(slots)
    for idx in indexes:
        if idx["lo"] > hi or idx["hi"] < lo:
            continue
        f = folder / f"rec3_{utc(idx['start'])}.jsonl.gz"
        if sha(f) != idx["sha256"]:
            raise OSError(f"recording digest mismatch: {f.name}")
        with gzip.open(f, "rb") as fh:
            for line in fh:
                row = loads(line)
                if row["s"] in slots and row["k"] != "trunc":
                    have[identity(row)] += 1
    return have


def restore(folder, indexes, slots, client):
    """Deterministic names make a restart before checkpoint safe to replay."""
    if not slots:
        return None
    bf = folder / "backfill"
    name = f"bf3_{utc(indexes[0]['start'])}_{slots[0]}_{slots[-1]}"
    mark = bf / "batches" / f"{name}.json"
    out = bf / f"{name}.jsonl.gz"
    if mark.exists():
        prev = read(mark)
        if prev["slots"] != slots or (prev["file"] and sha(out) != prev["sha256"]):
            raise OSError(f"inconsistent recovery batch {name}")
        return prev
    check_space(folder)
    have = live_ids(folder, indexes, set(slots))
    added = Counter()
    totals = Counter()
    new_slots = []
    temp = out.with_suffix(".gz.part")
    with gzip.open(temp, "wb", compresslevel=2) as f:
        for slot in slots:
            block = client.block(slot)
            rows = list(block_rows(slot, block))
            totals.update(row["k"] for row in rows)
            # Equality is by signature and event identity, not by the presence
            # of some trade in the slot. Repeated trades stay distinct.
            recovered = list(missing(rows, have))
            if recovered:
                new_slots.append(slot)
            for row in recovered:
                f.write(dumps(row) + b"\n")
                added[row["k"]] += 1
    if added:
        with temp.open("rb") as f:
            os.fsync(f.fileno())
        os.replace(temp, out)
    else:
        temp.unlink()
    status = dict(slots=slots, with_new=new_slots, counts=dict(totals), added=dict(added),
                  file=out.name if added else None, sha256=sha(out) if added else None,
                  tool=VERSION, peer=client.peer, written=int(time.time()))
    atomic(mark, status)
    return status


def process(folder, client, settle=1200, *, max_minutes=None, now=None, budget=780):
    """Walk forward through settled, sealed minutes. Missing minutes widen the next range."""
    folder = Path(folder)
    if read(folder / "layout.json")["layout"] != "q000-minute-v1":
        raise ValueError("requires the indexed recording layout")
    check_space(folder)
    bf = folder / "backfill"
    bf.mkdir(exist_ok=True)
    progress = bf / "progress.json"
    cursor = read(progress) if progress.exists() else dict(through=None, high=None, minutes=0,
                                                           checked=0, added={}, produced=0)
    now = time.time() if now is None else now
    until = time.monotonic() + budget
    paths = sorted((folder / "index").glob("????????_????.json"))
    through = cursor["through"]
    work = [i for i, p in enumerate(paths) if not through or p.stem > through]
    count = 0
    for i in work:
        idx = read(paths[i])
        if idx["start"] + 60 + settle > now or (max_minutes and count >= max_minutes):
            break
        if time.monotonic() >= until:
            break
        check_space(folder)
        # A delayed socket can write rows for an earlier minute, and a reconnect
        # can span a minute boundary. Use the neighbouring sealed evidence too.
        keys = paths[max(0, i-6):i+7]
        indexes = [read(p) for p in keys]
        stamp = paths[i].stem
        lo = cursor["high"] + 1 if cursor["high"] is not None else idx["lo"]
        high = max(lo - 1, idx["hi"])
        added = Counter()
        checked = produced = 0
        while lo <= high:
            check_space(folder)
            hi = min(lo + MAX_SPAN - 1, high)
            plan = bf / "plans" / f"{stamp}_{lo}_{hi}.json"
            if plan.exists():
                drawn = read(plan)
            else:
                slots = client.produced(lo, hi)
                drawn = dict(low=lo, high=hi, produced=len(slots), slots=candidates(slots, indexes))
                atomic(plan, drawn)  # persist the plan BEFORE any recovery output
            produced += drawn["produced"]
            selected = drawn["slots"]
            for j in range(0, len(selected), BATCH):
                if time.monotonic() >= until:
                    return cursor
                result = restore(folder, indexes, selected[j:j+BATCH], client)
                checked += len(result["slots"])
                added.update(result["added"])
            lo = hi + 1
        count += 1
        cursor.update(through=stamp, high=high, minutes=cursor["minutes"]+1,
                      checked=cursor["checked"]+checked, produced=cursor["produced"]+produced,
                      added=dict(Counter(cursor["added"]) + added), updated=int(time.time()))
        atomic(progress, cursor)
        print(f"{stamp} produced={produced} fetched={checked} added={dict(added)}", flush=True)
    return cursor


def run(folder, settle=1200, max_minutes=None, budget=780):
    folder = Path(folder)
    with (folder / "recovery.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("another recovery or daily snapshot is in progress", flush=True)
            return
        client = Client()
        try:
            return process(folder, client, settle, max_minutes=max_minutes, budget=budget)
        finally:
            print(f"{client.peer} calls={client.calls} compressed_bytes={client.wire_bytes}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    parser.add_argument("--settle", type=int, default=1200)
    parser.add_argument("--budget", type=int, default=780)
    parser.add_argument("--max-minutes", type=int)
    args = parser.parse_args()
    try:
        run(args.folder, args.settle, args.max_minutes, args.budget)
    except LowSpace as exc:
        print(exc, file=sys.stderr)
        sys.exit(DISK_EXIT)
    except Unavailable as exc:
        print(f"range still pending: {exc}", file=sys.stderr)
        sys.exit(75)
