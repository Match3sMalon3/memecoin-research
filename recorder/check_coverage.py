#!/usr/bin/env python3
"""check_coverage.py — how complete is the recording? (v2, exact gap count)

Every pump.fun trade records the curve's reserves AFTER the trade. So the reserves
BEFORE a trade (after-reserves minus the trade itself) must equal the after-reserves
of the previous trade on the same token. When they don't match, at least one trade
between them was missed. That gives an exact count of breaks in the record.

All recorded trades are chained, including zero-fee system trades (e.g. pump.fun buybacks), which also move the reserves.

Run:  python3 check_coverage.py            (reads ./pump_data)
      python3 check_coverage.py pump_data 6   (only the last 6 hours)
"""
import collections, glob, gzip, json, sys, time

folder = sys.argv[1] if len(sys.argv) > 1 else "pump_data"
hours = float(sys.argv[2]) if len(sys.argv) > 2 else None
cutoff = (time.time() - hours * 3600) * 1000 if hours else 0

by_mint = collections.defaultdict(list)
n_all = 0
for f in sorted(glob.glob(f"{folder}/pump_*.jsonl.gz")):  # includes *.repaired.jsonl.gz
    try:
        for line in gzip.open(f, "rt"):
            try: r = json.loads(line)
            except ValueError: continue          # last line may be mid-write
            n_all += 1
            if r[0] < cutoff: continue                   # time window
            by_mint[r[3]].append(r)
    except (EOFError, OSError):
        pass                                     # file still being written
if not by_mint:
    sys.exit("No data yet.")

# Chain on the token side of the curve: tokens are in the same units for every
# trade type (SOL-quoted, other-quoted and zero-fee system trades alike).
def after(r):  return round(r[10] * 1e6)
def before(r):
    t = round(r[6] * 1e6)
    return after(r) + t if r[4] else after(r) - t

pairs = breaks = 0
first = min(r[0] for v in by_mint.values() for r in v)
last = max(r[0] for v in by_mint.values() for r in v)
for v in by_mint.values():
    seen = set(); v = [r for r in v if not ((r[2], r[5], r[6]) in seen or seen.add((r[2], r[5], r[6])))]
    v.sort(key=lambda r: (r[1], r[0]))
    states = {after(r) for r in v}
    for prev, cur in zip(v, v[1:]):
        pairs += 1
        if before(cur) != after(prev) and before(cur) not in states:
            breaks += 1

rate = breaks / max(pairs, 1)
n_rep = sum(1 for v in by_mint.values() for r in v if len(r) > 15)
print(f"rows on disk: {n_all:,}  |  checked: {pairs + len(by_mint):,} trades on {len(by_mint):,} tokens over {(last - first) / 3.6e6:.1f} h  |  recovered by repair: {n_rep:,}")
print(f"breaks (a trade missing just before): {breaks:,} of {pairs:,} = {rate:.1%}")
print("verdict:", "good (under 3% breaks)" if rate < 0.03 else
      "usable with care (3-10%)" if rate < 0.10 else
      "too gappy for exit research (over 10%)")
