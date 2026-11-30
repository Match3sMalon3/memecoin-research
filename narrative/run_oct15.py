"""Descriptive run of the family tracker on the 15 Oct 2026 launches (development data).

Outcome-blind by design: no price, volume or graduation columns are read here. Outcome analyses
are pre-registered in docs/SG-cycle1.md (SG-H1..H3) and are NOT run in this cycle.
"""
import json, time, sys
import duckdb, pandas as pd
from narrative.families import Launch, track

SRC = [a for a in sys.argv[1:] if not a.startswith("--")][0] if any(not a.startswith("--") for a in sys.argv[1:]) else "/home/claude/kol/oct/launches.parquet"
TAG = "_v0grow" if "--grow" in sys.argv else ""
OUT = f"narrative/oct15_families{TAG}.parquet"

df = duckdb.sql(f"select ts, slot, idx, mint, name, symbol from '{SRC}'").df()
launches = [Launch(int(r.ts), int(r.slot), int(r.idx), r.mint, r.name, r.symbol) for r in df.itertuples()]
t0 = time.time()
GROW = "--grow" in sys.argv
rows = track(launches, grow_keys=GROW)
dt = time.time() - t0
out = pd.DataFrame(rows)
out.to_parquet(OUT, index=False)

# real-data prefix invariance check at three cut points
for cut in (5000, 20000, 40000):
    part = track(sorted(launches, key=lambda l: (l.slot, l.idx, l.mint))[:cut], grow_keys=GROW)
    assert part == rows[:cut], cut

a = out[out.family_id.notna()]
sizes = a.groupby("family_id").size()
summary = dict(
    grow_keys=GROW,
    n_launches=len(out), runtime_s=round(dt, 1),
    unassignable=int(out.family_id.isna().sum()),
    n_families=int(sizes.size),
    singleton_families=int((sizes == 1).sum()),
    launches_in_multi_member_families=int(sizes[sizes > 1].sum()),
    share_launches_rank_gt1=round(float((a.rank_in_family > 1).mean()), 4),
    family_size_quantiles={str(q): float(sizes.quantile(q)) for q in (0.5, 0.9, 0.99, 0.999)},
    max_family_size=int(sizes.max()),
    bridges_with_also_matches=int((a.also_matches != "").sum()),
    median_secs_since_family_first_for_rank_gt1=float(a[a.rank_in_family > 1].secs_since_family_first.median()),
    prefix_invariance_real_data="pass at 5000/20000/40000",
)
top = (a.groupby("family_id").agg(n=("mint", "size"), first_name=("name", "first"), first_symbol=("symbol", "first"),
                                   first_ts=("ts", "min"), span_s=("ts", lambda s: int(s.max() - s.min())))
       .sort_values("n", ascending=False).head(20))
summary["top20_families"] = top.reset_index().to_dict(orient="records")
json.dump(summary, open(f"narrative/oct15_summary{TAG}.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in summary.items() if k != "top20_families"}, indent=1))
print(top.to_string())
