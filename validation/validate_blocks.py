#!/usr/bin/env python3
"""
validate_blocks.py v3 (4 Dec 2026): daily completeness check of the v3 recording against canonical blocks (Q000).
v2 (curve trades only) is kept as validate_blocks_v2.py.

For one UTC day (or a test window) it draws a seeded random sample of produced slots inside the recorded slot
range, plus slots around every connection drop in recorder_log.txt, reads each canonical block (recorder/blocks.py),
and checks event by event whether the recording (live rows plus backfill rows) has it. Matching is on event identity
with multiplicity: curve trades (signature, mint, side, SOL, tokens, wallet), PumpSwap trades (signature, pool,
side, quote, base, wallet) and failed transactions (signature).

Gate (Q000, per day): at least --min-blocks random blocks read; for each kind (c curve, a PumpSwap, fail) the lower
end of the 95% bootstrap interval of completeness (random stratum, resampling whole blocks) is at least --threshold.
Reconnect-window slots are reported separately and do not enter the gate. The report says which tool versions made
the data, read from the recorder log, so later summaries can count fix rounds.

Writes OUT/validation/<day>.json. Read-only on the recording.
Usage: python3 validate_blocks.py OUT [--day YYYYMMDD] [--random 300] [--reconnect 60] [--threshold 0.99]
       python3 validate_blocks.py OUT --window START_EPOCH END_EPOCH --random 40     (tests)
"""
import argparse, bisect, calendar, glob, gzip, json, os, random, re, sys, time
from collections import Counter
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recorder"))
import blocks as B   # noqa: E402

VERSION = "validate_blocks v3 2026-12-04"
KINDS = ("c", "a", "fail")


def files_for(folder, t0, t1):
    out = []
    for f in sorted(glob.glob(os.path.join(folder, "rec3_*.jsonl.gz"))):
        st = calendar.timegm(time.strptime(os.path.basename(f)[5:18], "%Y%m%d_%H%M"))
        if st < t1 + 3600 and st > t0 - 2 * 3600: out.append(f)
    return out


def rows(path):
    try:
        with gzip.open(path, "rt") as fh:
            for line in fh:
                try: yield json.loads(line)
                except ValueError: continue
    except (EOFError, OSError):
        return


def slot_clock(files, t0, t1):
    """(receive_ms, slot) pairs inside the window, thinned; and the window's slot range."""
    pts, lo, hi = [], None, None
    for f in files:
        for i, r in enumerate(rows(f)):
            t = r.get("r", 0) / 1000
            if t0 <= t < t1:
                lo = r["s"] if lo is None else min(lo, r["s"]); hi = r["s"] if hi is None else max(hi, r["s"])
                if i % 500 == 0: pts.append((t, r["s"]))
    return sorted(pts), lo, hi


def drops(folder, t0, t1):
    """Connection drops in the window from recorder_log.txt: list of (start, end) epoch seconds."""
    out = []; lp = os.path.join(folder, "recorder_log.txt")
    if not os.path.exists(lp): return out
    for line in open(lp):
        m = re.match(r"(\S+) \[(\S+)\] reconnected after ([\d.]+)s", line)
        if not m: continue
        end = datetime.fromisoformat(m.group(1)).timestamp(); start = end - float(m.group(3))
        if t0 <= end < t1: out.append((start, end))
    return out


def versions(folder, t0, t1):
    v = set(); lp = os.path.join(folder, "recorder_log.txt")
    if os.path.exists(lp):
        cur = None
        for line in open(lp):
            m = re.search(r"start (pump_recorder v\S+ \S+)", line)
            if m: cur = m.group(1)
            ts = line.split(" ", 1)[0]
            try: t = datetime.fromisoformat(ts).timestamp()
            except ValueError: continue
            if cur and t0 <= t < t1: v.add(cur)
    return sorted(v)


def recorded(folder, files, wanted):
    have = Counter()
    for f in files:
        for r in rows(f):
            if r["s"] in wanted and r["k"] != "trunc": have[B.ident(r)] += 1
    for f in glob.glob(os.path.join(folder, "backfill", "bf3_*.jsonl.gz")):
        for r in rows(f):
            if r["s"] in wanted and not r.get("live"): have[B.ident(r)] += 1
    return have


def compare(slots, have):
    """per block: {kind: (matched, total)}"""
    out = {}
    for s in slots:
        st, _, canon = B.block_rows(s)
        if st != "ok": out[s] = st; continue
        need = Counter(B.ident(r) for r in canon); per = {}
        for i, n in need.items():
            k = i[0]; m, t = per.get(k, (0, 0)); per[k] = (m + min(n, have.get(i, 0)), t + n)
        out[s] = per
    return out


def summarise(res, seed):
    ok = {s: v for s, v in res.items() if isinstance(v, dict)}
    blocks = list(ok.values()); rng = random.Random(seed); out = {}
    for k in KINDS:
        m = sum(b.get(k, (0, 0))[0] for b in blocks); t = sum(b.get(k, (0, 0))[1] for b in blocks)
        boots = []
        for _ in range(2000):
            smp = [blocks[rng.randrange(len(blocks))] for _ in blocks] if blocks else []
            bm = sum(b.get(k, (0, 0))[0] for b in smp); bt = sum(b.get(k, (0, 0))[1] for b in smp)
            if bt: boots.append(bm / bt)
        boots.sort()
        out[k] = dict(matched=m, total=t, completeness=(m / t if t else None),
                      ci_low=(boots[int(0.025 * len(boots))] if boots else None),
                      ci_high=(boots[int(0.975 * len(boots)) - 1] if boots else None))
    out["blocks_ok"] = len(blocks)
    out["blocks_not_ok"] = dict(Counter(v for v in res.values() if not isinstance(v, dict)))
    out["missed_examples"] = []
    return out


def run(folder, t0, t1, label, n_random, n_reconnect, threshold, min_blocks):
    files = files_for(folder, t0, t1)
    pts, lo, hi = slot_clock(files, t0, t1)
    if lo is None: sys.exit("no recording in this window")
    prod = B.produced(lo, hi)
    if prod is None: sys.exit("getBlocks failed; rerun later")
    rng = random.Random(f"{label}-random")
    rand = sorted(rng.sample(prod, min(n_random, len(prod))))
    times, sl = [p[0] for p in pts], [p[1] for p in pts]
    near = set(); ps = set(prod)
    for a, b in drops(folder, t0, t1):
        i, j = bisect.bisect_left(times, a), bisect.bisect_left(times, b)
        s0 = sl[max(i - 1, 0)] if sl else lo; s1 = sl[min(j, len(sl) - 1)] if sl else hi
        near |= {s for s in range(s0 - 5, s1 + 6) if s in ps}
    rec = sorted(random.Random(f"{label}-reconnect").sample(sorted(near), min(n_reconnect, len(near))))
    have = recorded(folder, files, set(rand) | set(rec))
    r_rand, r_rec = compare(rand, have), compare(rec, have)
    sr, sc = summarise(r_rand, f"{label}-boot"), summarise(r_rec, f"{label}-boot2")
    gate = sr["blocks_ok"] >= min_blocks and all(sr[k]["ci_low"] is not None and sr[k]["ci_low"] >= threshold for k in KINDS)
    rep = dict(tool=VERSION, label=label, window=[t0, t1], slot_range=[lo, hi], produced_slots=len(prod),
               threshold=threshold, min_blocks=min_blocks, passed=gate, random=sr, reconnect=sc,
               drops=len(drops(folder, t0, t1)), recorder_versions=versions(folder, t0, t1),
               per_block={str(s): v for s, v in r_rand.items()}, written=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    os.makedirs(os.path.join(folder, "validation"), exist_ok=True)
    out = os.path.join(folder, "validation", f"{label}.json")
    json.dump(rep, open(out + ".tmp", "w"), indent=1); os.replace(out + ".tmp", out)
    print(json.dumps({k: rep[k] for k in ("label", "passed", "drops", "recorder_versions")}),
          {k: {x: sr[k][x] for x in ("completeness", "ci_low", "total")} for k in KINDS}, "blocks", sr["blocks_ok"])
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("--day"); ap.add_argument("--window", nargs=2, type=int)
    ap.add_argument("--random", type=int, default=300); ap.add_argument("--reconnect", type=int, default=60)
    ap.add_argument("--threshold", type=float, default=0.99); ap.add_argument("--min-blocks", type=int, default=300)
    a = ap.parse_args()
    if a.window:
        t0, t1 = a.window; label = f"window_{t0}_{t1}"
    else:
        d = a.day or (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y%m%d")
        t0 = calendar.timegm(time.strptime(d, "%Y%m%d")); t1 = t0 + 86400; label = d
    run(a.folder, t0, t1, label, a.random, a.reconnect, a.threshold, a.min_blocks)
