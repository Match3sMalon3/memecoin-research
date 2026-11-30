"""SG cycle 2: SG-H1 v2 and SG-H2 v2 exactly as pre-registered in docs/SG-cycle2-spec.md (commit 147a976).

Run: python3 -m narrative.sg2_outcomes [burnin_hours]   (4 = primary; 0 and 8 = declared sensitivity)
Post-hoc (labelled, no verdict): --exact-only restricts members to exact-key matches (annotation found
containment precision 0.08).
"""
import sys, json
import numpy as np, pandas as pd, duckdb

DAY0 = 1792022400                      # 15 Oct 2026 00:00 UTC
H, W = 3600, 6 * 3600
WSOL = "So11111111111111111111111111111111111111112"
UP = "/home/claude/upstream_r3/up*.parquet"
LAUNCH = "/home/claude/kol/oct/launches.parquet"
COMP = "/home/claude/kol/completions.parquet"
burn = int([a for a in sys.argv[1:] if not a.startswith("--")][0]) if any(not a.startswith("--") for a in sys.argv[1:]) else 4
EXACT = "--exact-only" in sys.argv
TAG = f"b{burn}" + ("_exact_posthoc" if EXACT else "")
rng = np.random.default_rng(1)
B = 2000

fam = pd.read_parquet("narrative/oct15_families.parquet")
q = duckdb.sql(f"select mint, quote_mint from '{LAUNCH}'").df()
fam = fam.merge(q, on="mint", how="left")
fam = fam[fam.family_id.notna()].copy()
fam["family_id"] = fam.family_id.astype(int)
f0 = fam.groupby("family_id").ts.transform("min")          # first observed launch (any quote)
fam["f0"] = f0
lo, hi = DAY0 + burn * 3600, DAY0 + 17 * 3600
m = fam[(fam.f0 >= lo) & (fam.f0 <= hi) & (fam.ts <= fam.f0 + W) & (fam.quote_mint == WSOL)].copy()
if EXACT:
    founder_keys = fam[fam.rank_in_family == 1].set_index("family_id")["keys"].to_dict()
    m = m[m.apply(lambda r: r.rank_in_family == 1 or bool(set(r["keys"].split("|")) & set(founder_keys[r.family_id].split("|"))), axis=1)]
assert (m.ts + H <= DAY0 + 86400).all(), "observation-window barrier violated"

con = duckdb.connect()
con.register("m", m[["mint", "ts"]])
y = con.sql(f"""
  select m.mint, coalesce(max(u.r3) / 1e9, 0) as Y
  from m left join (select mint, ts, r3 from '{UP}' where venue = 'curve' and not failed) u
    on u.mint = m.mint and u.ts >= m.ts and u.ts <= m.ts + {H}
  group by m.mint""").df()
g = con.sql(f"select mint, complete_ts from '{COMP}'").df()
m = m.merge(y, on="mint", how="left").merge(g, on="mint", how="left")
m["Y"] = m.Y.fillna(0.0)
m["G"] = (m.complete_ts.notna() & (m.complete_ts <= m.ts + H)).astype(int)

# family-level
m = m.sort_values(["family_id", "slot", "idx", "mint"])
m["N"] = m.groupby("family_id").mint.transform("size")
m["srank"] = m.groupby("family_id").cumcount() + 1            # rank among SOL-quoted members
m = m[m.N >= 5].copy()
mx = m.groupby("family_id").Y.transform("max")
m["is_max"] = (m.Y == mx).astype(float)
m["w"] = m.is_max / m.groupby("family_id").is_max.transform("sum")
act = m.groupby("family_id").Y.max() >= 1.0
n_fam_all, n_inactive = int(act.size), int((~act).sum())
a = m[m.family_id.isin(act[act].index)].copy()
fams = a.family_id.unique()

def boot(stat_fn, idx_groups):
    vals = []
    for _ in range(B):
        s = rng.choice(len(idx_groups), len(idx_groups), replace=True)
        vals.append(stat_fn(np.concatenate([idx_groups[i] for i in s])))
    return np.percentile(vals, [2.5, 97.5]).round(4).tolist()

groups = [np.flatnonzero(a.family_id.values == f) for f in fams]
first = a[a.srank == 1].set_index("family_id")
e1_per = (first.w - 1.0 / first.N).reindex(fams).values
fam_pos = {f: i for i, f in enumerate(fams)}
E1 = float(e1_per.mean())
E1_ci = np.percentile([e1_per[rng.integers(0, len(fams), len(fams))].mean() for _ in range(B)], [2.5, 97.5]).round(4).tolist()

def spear(df):
    out = []
    for f, d in df.groupby("family_id"):
        if d.Y.nunique() > 1:
            out.append(pd.Series(d.srank.values).corr(pd.Series(d.Y.values), method="spearman"))
    return np.array(out)
sp = spear(a)
E3 = float(np.nanmean(sp)); E3_ci = np.percentile([np.nanmean(sp[rng.integers(0, len(sp), len(sp))]) for _ in range(B)], [2.5, 97.5]).round(4).tolist()

a["rb"] = pd.cut(a.srank, [0, 1, 2, 3, 5, 10 ** 6], labels=["1", "2", "3", "4-5", "6+"])
a["sb"] = pd.cut(a.N, [4, 9, 19, 10 ** 6], labels=["5-9", "10-19", "20+"])
E2 = {}
for sb, d in a.groupby("sb", observed=True):
    nf = d.family_id.nunique()
    E2[str(sb)] = {"families": int(nf)}
    for rb, e in d.groupby("rb", observed=True):
        E2[str(sb)][str(rb)] = dict(win_share=round(float(e.w.sum() / nf), 4),
                                    null_share=round(float((1.0 / e.N).sum() / nf), 4))

def verdict(est, ci, delta):
    if ci[0] > 0 and est >= delta: return "supported within scope"
    if ci[0] > 0: return "positive but small"
    if ci[1] < 0: return "disproved within scope (first members win less than chance)"
    return "inconclusive"

# H2: within-family OLS
a["hour"] = ((a.ts - DAY0) // 3600).astype(int)
a["x"] = np.log1p(a.family_n_prior_3600s.astype(float))
a["lr"] = np.log(a.rank_in_family.astype(float))
a["y"] = np.log1p(a.Y)
a["sh"] = a.Y / a.groupby("family_id").Y.transform("sum")
H_d = pd.get_dummies(a.hour, prefix="h", drop_first=True, dtype=float)

def within_slope(idx, yname):
    d = a.iloc[idx]
    X = pd.concat([d[["x", "lr"]], H_d.iloc[idx]], axis=1)
    k = d.family_id.values
    Xd = X - X.groupby(k).transform("mean")
    Yd = d[yname] - d[yname].groupby(k).transform("mean")
    return float(np.linalg.lstsq(Xd.values, Yd.values, rcond=None)[0][0])

def boot_slope(yname):
    est = within_slope(np.arange(len(a)), yname)
    vals = []
    for _ in range(B):
        s = rng.integers(0, len(groups), len(groups))
        idx = np.concatenate([groups[i] for i in s])
        # duplicate families must be distinct fixed effects: relabel
        d = a.iloc[idx].copy()
        d["family_id"] = np.concatenate([np.full(len(groups[i]), k) for k, i in enumerate(s)])
        X = pd.concat([d[["x", "lr"]].reset_index(drop=True), H_d.iloc[idx].reset_index(drop=True)], axis=1)
        Y = d[yname].reset_index(drop=True)
        k = d.family_id.values
        Xd = X - X.groupby(k).transform("mean"); Yd = Y - Y.groupby(k).transform("mean")
        vals.append(float(np.linalg.lstsq(Xd.values, Yd.values, rcond=None)[0][0]))
    return round(est, 4), np.percentile(vals, [2.5, 97.5]).round(4).tolist()

h2a = boot_slope("y")
h2b = boot_slope("sh")
fl = a.groupby("family_id").agg(N=("mint", "size"), tot=("Y", "sum"))
narr = np.polyfit(np.log(fl.N), np.log1p(fl.tot), 1)[0]

def v2(est, ci):
    if ci[1] < 0: return "supported within scope (negative slope)"
    if ci[0] > 0: return "disproved within scope (positive slope)"
    return "inconclusive"

res = dict(tag=TAG, burnin_h=burn, exact_only_posthoc=EXACT, identification="weak (lexical precision 0.60 < 0.70)",
           families_N_ge_5=n_fam_all, inactive_families=n_inactive, active_families=int(len(fams)),
           members=int(len(a)), graduated_in_window=int(a.G.sum()), zero_outcome_members=int((a.Y == 0).sum()),
           families_with_tied_max=int((a.groupby("family_id").is_max.sum() > 1).sum()),
           H1=dict(E1=round(E1, 4), E1_ci=E1_ci, verdict=verdict(E1, E1_ci, 0.05),
                   mean_null=round(float((1.0 / first.N).mean()), 4), mean_first_win=round(float(first.w.mean()), 4),
                   E4_later_collective=round(1 - float(first.w.mean()), 4),
                   E3_spearman_rank_Y=round(E3, 4), E3_ci=E3_ci, E3_families=int(len(sp)), E2=E2),
           H2=dict(H2a_slope=h2a[0], H2a_ci=h2a[1], H2a_verdict=v2(*h2a),
                   H2b_share_slope=h2b[0], H2b_ci=h2b[1],
                   narrative_level_elasticity_total_vs_N=round(float(narr), 4)))
json.dump(res, open(f"narrative/sg2_results_{TAG}.json", "w"), indent=1)
print(json.dumps(res, indent=1))
