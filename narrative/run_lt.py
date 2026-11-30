"""Run tracker v0.1 (frozen semantics) and v0.2 (exact keys only) over loopholetape launches, streaming,
ordered by (t0, mint). Outcome-blind: no outcome columns are read here."""
import time, duckdb, pandas as pd
from narrative.families import Launch
from narrative.stream import FamilyTracker
SRC = "/home/claude/ext_data/loopholetape/data/launches/*.parquet"
df = duckdb.sql(f"select mint, t0, name, symbol from '{SRC}' order by t0, mint").df()
ls = [Launch(int(r.t0), i, 0, r.mint, r.name if isinstance(r.name, str) else None,
             r.symbol if isinstance(r.symbol, str) else None) for i, r in enumerate(df.itertuples())]
import sys
COLS = ["mint", "ts", "keys", "family_id", "rank_in_family", "family_first_ts", "also_matches", "family_n_prior_3600s"]
VERS = {"v01": True, "v02": False}
for tag in (sys.argv[1:] or list(VERS)):
    contain = VERS[tag]
    t = time.time(); ft = FamilyTracker(contain=contain)
    cols = {c: [] for c in COLS}          # column lists, not row dicts (2.3M dicts exhausted memory)
    for l in ls:
        r = ft.add(l)
        for c in COLS:
            cols[c].append(r[c])
    out = pd.DataFrame(cols); del cols
    out["t0"] = df.t0.values
    out.to_parquet(f"narrative/lt_families_{tag}.parquet", index=False)
    a = out[out.family_id.notna()]
    print(tag, len(out), "families", a.family_id.nunique(), "rank>1 share", round((a.rank_in_family > 1).mean(), 3),
          "secs", round(time.time() - t, 1), flush=True)
