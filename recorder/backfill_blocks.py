#!/usr/bin/env python3
"""
backfill_blocks.py v3 (4 Dec 2026): recover what the live recorder (v3) missed, from canonical blocks.
v2 (curve trades only) is kept as backfill_blocks_v2.py.

Works one live hour file (rec3_YYYYMMDD_HH.jsonl.gz) at a time, so memory stays small on a 1 GB machine.
An hour is processed once the next hour's file has existed for --settle seconds (its blocks are finalized).
Its slot range runs from its first slot to the slot before the next file's first slot. Candidate slots:
  - every slot in the range with no live row of any kind (at ~280 pump.fun/PumpSwap transactions per second a
    produced block without one is a miss), and
  - every slot where a transaction's logs were truncated by the node (k=trunc rows).
Skipped slots are confirmed with getBlocks and logged 'skipped', never confused with RPC failures.
Outputs (live files are only read):
  OUT/backfill/bf3_<hour>.jsonl.gz   recovered rows, src="B", live=true/false (already in the live recording?)
  OUT/backfill/slots.jsonl           per-slot outcome; slots not 'ok'/'skipped' are retried on the next run
  OUT/backfill/hours_done.txt        hours finished (all candidate slots ok or skipped)
  OUT/backfill/MANIFEST.jsonl        every chunk with sha256

Usage: python3 backfill_blocks.py OUT [--settle 1200] [--max-hours N]
"""
import argparse, calendar, glob, gzip, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blocks as B   # noqa: E402

VERSION = "backfill_blocks v3 2026-12-04"


def scan(path, want_ids_for=None):
    """-> (slots, truncated slots, identities of rows in want_ids_for slots, first slot)"""
    slots, trunc, ids, first = set(), set(), set(), None
    try:
        with gzip.open(path, "rt") as fh:
            for line in fh:
                try: r = json.loads(line)
                except ValueError: continue
                s = r["s"]; slots.add(s)
                if first is None or s < first: first = s
                if r["k"] == "trunc": trunc.add(s)
                elif want_ids_for is not None and s in want_ids_for: ids.add(B.ident(r))
    except (EOFError, OSError):
        pass
    return slots, trunc, ids, first


def hour_of(path):
    return os.path.basename(path)[5:18]          # rec3_YYYYMMDD_HHMM.jsonl.gz -> YYYYMMDD_HHMM


def start_of(path):
    return calendar.timegm(time.strptime(hour_of(path), "%Y%m%d_%H%M"))


def process_hour(folder, path, nxt, done_slots):
    bf = os.path.join(folder, "backfill")
    slots, trunc, _, lo = scan(path)
    _, _, _, nlo = scan(nxt)
    if lo is None or nlo is None: return "empty"
    hi = nlo - 1
    cand = sorted((set(range(lo, hi + 1)) - slots) | trunc)
    todo = [s for s in cand if done_slots.get(s) not in ("ok", "skipped")]
    if not todo: return "done"
    prod = B.produced(todo[0], todo[-1])
    if prod is None: return "rpc"
    prod = set(prod)
    ids = scan(path, want_ids_for=set(todo) & trunc)[2] | scan(nxt, want_ids_for=set(todo) & trunc)[2]
    rows, log_lines, failed = [], [], 0
    for slot in todo:
        if slot not in prod: st, r = "skipped", []
        else: st, _, r = B.block_rows(slot)
        for x in r: x["src"] = "B"; x["live"] = B.ident(x) in ids
        if st == "ok": rows += r
        failed += st not in ("ok", "skipped")
        log_lines.append(json.dumps(dict(slot=slot, status=st, events=len(r), new=sum(not x["live"] for x in r))) + "\n")
    if rows:
        name = f"bf3_{hour_of(path)}_{int(time.time())}.jsonl.gz"; out = os.path.join(bf, name)
        with gzip.open(out + ".tmp", "wt") as fh:
            for r in rows: fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        os.replace(out + ".tmp", out)
        with open(os.path.join(bf, "MANIFEST.jsonl"), "a") as m:
            m.write(json.dumps(dict(file=name, sha256=hashlib.sha256(open(out, "rb").read()).hexdigest(), rows=len(rows),
                                    slot_from=lo, slot_to=hi, tool=VERSION,
                                    written=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))) + "\n")
    with open(os.path.join(bf, "slots.jsonl"), "a") as f:     # after the rows are safely on disk
        f.writelines(log_lines)
    for line in log_lines:
        r = json.loads(line); done_slots[r["slot"]] = r["status"]
    return "retry" if failed else "done"


def run(folder, settle=1200, max_hours=10**6):
    if os.path.exists(os.path.join(folder, "layout.json")):
        raise SystemExit("indexed recording: use recorder/recover_minutes.py instead")
    bf = os.path.join(folder, "backfill"); os.makedirs(bf, exist_ok=True)
    hd = os.path.join(bf, "hours_done.txt")
    finished = set(open(hd).read().split()) if os.path.exists(hd) else set()
    files = sorted(glob.glob(os.path.join(folder, "rec3_*.jsonl.gz")))
    done_slots = {}
    sp = os.path.join(bf, "slots.jsonl")
    if os.path.exists(sp):
        for line in open(sp):
            try: r = json.loads(line); done_slots[r["slot"]] = r["status"]
            except ValueError: pass
    n = 0
    for path, nxt in zip(files, files[1:]):
        h = hour_of(path)
        if h in finished or time.time() - start_of(nxt) < settle:
            continue                                     # not finalized yet: blocks must settle first
        st = process_hour(folder, path, nxt, done_slots)
        print(f"{VERSION}: hour {h}: {st}", flush=True)
        if st in ("done", "empty"):
            with open(hd, "a") as f: f.write(h + "\n")
        n += 1
        if n >= max_hours: break


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("--settle", type=int, default=1200)
    ap.add_argument("--max-hours", type=int, default=10**6)
    a = ap.parse_args()
    run(a.folder, a.settle, a.max_hours)
