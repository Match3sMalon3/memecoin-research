"""SG-H1c exactly as pre-registered in docs/LT-cycle1-spec.md §2 (commit add7f59).
Run: python3 -m narrative.sg_h1c v01|v02"""
import sys, json, numpy as np, pandas as pd, duckdb
TAG = sys.argv[1] if len(sys.argv) > 1 else "v01"
EXCL = "--exclude-selfcomplete" in sys.argv   # amendment A1 sensitivity
SUF = "_A1excl" if EXCL else ""
SRC = "/home/claude/ext_data/loopholetape/data/launches/*.parquet"
W, H = 6 * 3600, 3600
BURN = pd.Timestamp("2026-09-29", tz="UTC").timestamp()
rng = np.random.default_rng(1); B = 2000
fam = pd.read_parquet(f"narrative/lt_families_{TAG}.parquet")
lab = duckdb.sql(f"""select mint, peak_rs, f10_rs, (quote_asset='sol' and mayhem=0 and decoder_complete=1) as classic
                    from '{SRC}'""").df()
f = fam[fam.family_id.notna()].merge(lab, on="mint", how="left")
f["family_id"] = f.family_id.astype(int)
f["f0"] = f.groupby("family_id").t0.transform("min")
m = f[(f.f0 >= BURN) & (f.t0 <= f.f0 + W) & f.classic.fillna(False)].copy()
if EXCL:
    m = m[~(m.f10_rs >= 80)].copy()
m["Y"] = m.peak_rs.fillna(0.0)
m = m.sort_values(["family_id", "t0", "mint"])
m["N"] = m.groupby("family_id").mint.transform("size")
m = m[m.N >= 5].copy()
act = m.groupby("family_id").Y.max() >= 1.0
n_all, n_inact = int(act.size), int((~act).sum())
m = m[m.family_id.isin(act[act].index)].copy()


def null_share(ts):
    """exposure share under 'buyers spread evenly over live tokens', live = [t_i, t_i + H)."""
    ts = np.asarray(ts, float); ev = np.unique(np.concatenate([ts, ts + H])); ex = np.zeros(len(ts))
    for a, b in zip(ev[:-1], ev[1:]):
        live = (ts <= a) & (ts + H > a)
        if live.any():
            ex[live] += (b - a) / live.sum()
    return ex / ex.sum()


per = []
for fid, g in m.groupby("family_id"):
    y = g.Y.values; mx = y.max(); w = (y == mx).astype(float); w /= w.sum()
    s = null_share(g.t0.values)
    t5 = g.t0.values[4] - g.t0.values[0]
    per.append(dict(family_id=fid, N=len(g), win1=w[0], e1=w[0] - 1 / len(g), share1=y[0] / y.sum(), s1=s[0],
                    c1=y[0] / y.sum() - s[0], c2=w[0] - s[0], fast=t5 <= 600))
P = pd.DataFrame(per)


def ci(x):
    x = np.asarray(x); bs = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(B)]
    return [round(float(x.mean()), 4), [round(float(v), 4) for v in np.percentile(bs, [2.5, 97.5])]]


def verdict(est, lo, hi):
    if lo > 0 and est >= 0.05: return "first-mover advantage beyond crowding supported within scope"
    if lo > 0: return "positive but small"
    if hi < 0: return "first members do worse than crowding predicts (within scope)"
    return "inconclusive"


out = dict(tracker=TAG, exclude_selfcomplete=EXCL, families_N_ge_5=n_all, inactive=n_inact, active=len(P), members=int(len(m)),
           mean_first_win=round(float(P.win1.mean()), 4), mean_null_1_over_N=round(float((1 / P.N).mean()), 4),
           mean_crowding_null_share_first=round(float(P.s1.mean()), 4))
for name, sub in (("all", P), ("fast_forming", P[P.fast])):
    if len(sub) < 10:
        out[name] = dict(n=len(sub)); continue
    e1, c1, c2 = ci(sub.e1), ci(sub.c1), ci(sub.c2)
    out[name] = dict(n=len(sub), E1=e1, C1=c1, C2=c2, verdict_C1=verdict(c1[0], *c1[1]),
                     first_win=round(float(sub.win1.mean()), 4), first_share=round(float(sub.share1.mean()), 4),
                     null_share=round(float(sub.s1.mean()), 4))
P.to_parquet(f"narrative/out_h1c_{TAG}{SUF}.parquet", index=False)
json.dump(out, open(f"narrative/out_h1c_{TAG}{SUF}.json", "w"), indent=1)
print(json.dumps(out, indent=1))
