"""SG-H1c-R (amendment A2, commit cef008d): R1 copy response to visible founder demand, R2 horizon-matched
outcome, R3 excluding 15 Oct with day/week-clustered CIs. Run: python3 -m narrative.sg_h1c_r"""
import json, numpy as np, pandas as pd, duckdb
from sklearn.linear_model import LogisticRegression

LT = "/home/claude/ext_data/loopholetape/data"
BURN = pd.Timestamp("2026-09-29", tz="UTC").timestamp()
OCT15 = (pd.Timestamp("2026-10-15", tz="UTC").timestamp(), pd.Timestamp("2026-10-16", tz="UTC").timestamp())
rng = np.random.default_rng(1); B = 2000
L = duckdb.sql(f"select mint, t0, peak_rs, (quote_asset='sol' and mayhem=0 and decoder_complete=1) classic from '{LT}/launches/*.parquet'").df()
F = duckdb.sql(f"""select mint, age_s, f_rs from '{LT}/features/*.parquet' where f_rs is not null""").df()
res = {}


def day(ts):
    return pd.to_datetime(ts, unit="s", utc=True).dt.strftime("%Y-%m-%d")


def cluster_ci(vals, groups, stat=np.mean):
    vals = np.asarray(vals); groups = np.asarray(groups); u = np.unique(groups)
    idx = {g: np.flatnonzero(groups == g) for g in u}; bs = []
    for _ in range(B):
        s = rng.choice(u, len(u), replace=True)
        bs.append(stat(vals[np.concatenate([idx[g] for g in s])]))
    return [round(float(x), 4) for x in np.percentile(bs, [2.5, 97.5])]


for tag in ("v01", "v02"):
    fam = pd.read_parquet(f"narrative/lt_families_{tag}.parquet", columns=["mint", "family_id", "rank_in_family", "t0"])
    f = fam[fam.family_id.notna()].merge(L[["mint", "classic", "peak_rs"]], on="mint")
    f = f[f.classic.fillna(False)].copy(); f["family_id"] = f.family_id.astype(int)
    out = {}
    # ---------------- R1 (v02 primary; v01 reported too)
    founders = f[(f.rank_in_family == 1) & (f.t0 >= BURN)][["mint", "family_id", "t0"]]
    snap = F[(F.age_s >= 50) & (F.age_s <= 90)].copy(); snap["d"] = (snap.age_s - 60).abs()
    snap = snap.sort_values("d").drop_duplicates("mint")[["mint", "age_s", "f_rs"]]
    fo = founders.merge(snap, on="mint")
    fo["snap_t"] = fo.t0 + fo.age_s
    mem = f[f.rank_in_family > 1][["family_id", "t0"]]
    cnt = fo[["family_id", "snap_t", "t0"]].merge(mem, on="family_id", suffixes=("", "_m"))
    cnt = cnt[(cnt.t0_m > cnt.snap_t) & (cnt.t0_m <= cnt.t0 + 600)].groupby("family_id").size()
    fo["n_after"] = fo.family_id.map(cnt).fillna(0)
    fo["Y2"] = (fo.n_after >= 1).astype(int); fo["Y5"] = (fo.n_after >= 4).astype(int)
    fo["dec"] = pd.qcut(fo.f_rs.rank(method="first"), 10, labels=False) + 1
    fo["day"] = day(fo.t0)
    x = np.log1p(fo.f_rs.clip(lower=0)).values.reshape(-1, 1)
    r1 = dict(founders=len(fo), by_decile=fo.groupby("dec").agg(f_rs_median=("f_rs", "median"), p_Y2=("Y2", "mean"),
                                                                    p_Y5=("Y5", "mean"), n=("Y2", "size")).round(4).reset_index().to_dict("records"))
    for y in ("Y2", "Y5"):
        if fo[y].nunique() < 2:
            r1[f"{y}_slope"] = None; continue
        est = LogisticRegression().fit(x, fo[y]).coef_[0][0]
        days = fo.day.values; u = np.unique(days); ix = {d: np.flatnonzero(days == d) for d in u}; bs = []
        for _ in range(500):
            s = np.concatenate([ix[d] for d in rng.choice(u, len(u))])
            if fo[y].values[s].min() == fo[y].values[s].max():
                continue
            bs.append(LogisticRegression().fit(x[s], fo[y].values[s]).coef_[0][0])
        r1[f"{y}_slope"] = [round(float(est), 4), [round(float(v), 4) for v in np.percentile(bs, [2.5, 97.5])]]
    out["R1"] = r1
    # ---------------- R2 horizon-matched outcome
    y10 = F[F.age_s <= 600].sort_values("age_s").drop_duplicates("mint", keep="last")[["mint", "age_s", "f_rs"]]
    y10.loc[y10.age_s < 300, "f_rs"] = np.nan
    g = f.copy(); g["f0"] = g.groupby("family_id").t0.transform("min")
    g = g[(g.f0 >= BURN) & (g.t0 <= g.f0 + 6 * 3600)].merge(y10.rename(columns={"f_rs": "Y10"})[["mint", "Y10"]], on="mint", how="left")
    g["N"] = g.groupby("family_id").mint.transform("size"); g = g[g.N >= 5]
    miss = g.groupby("family_id").Y10.apply(lambda s: s.isna().any())
    n_missing = int(miss.sum()); g = g[g.family_id.isin(miss[~miss].index)]
    act = g.groupby("family_id").Y10.max() >= 1.0; n_inact = int((~act).sum()); g = g[g.family_id.isin(act[act].index)]
    from narrative.sg_h1c_helpers import null_share
    rows = []
    for fid, h in g.sort_values(["family_id", "t0", "mint"]).groupby("family_id"):
        y = h.Y10.clip(lower=0).values
        if y.sum() <= 0:
            continue
        s = null_share(h.t0.values, 600)
        rows.append(dict(family_id=fid, f0=h.t0.min(), c1=y[0] / y.sum() - s[0]))
    P2 = pd.DataFrame(rows)
    out["R2"] = dict(families_missing_outcome=n_missing, inactive=n_inact, active=len(P2),
                     C1=round(float(P2.c1.mean()), 4) if len(P2) else None,
                     C1_ci_family=cluster_ci(P2.c1, P2.family_id) if len(P2) else None,
                     C1_ci_day=cluster_ci(P2.c1, day(P2.f0)) if len(P2) else None)
    # ---------------- R3 exclude 15 Oct, clustered CIs (lifetime outcome, as L31)
    P = pd.read_parquet(f"narrative/out_h1c_{tag}.parquet")
    f0 = f.groupby("family_id").t0.min()
    P["f0"] = P.family_id.map(f0); P = P[~((P.f0 >= OCT15[0]) & (P.f0 < OCT15[1]))]
    d = day(P.f0); w = pd.to_datetime(P.f0, unit="s", utc=True).dt.isocalendar().week.astype(str).values
    out["R3"] = dict(families_ex_oct15=len(P), C1=round(float(P.c1.mean()), 4), ci_family=cluster_ci(P.c1, P.family_id),
                     ci_day=cluster_ci(P.c1, d), ci_week=cluster_ci(P.c1, w), days=int(d.nunique()), weeks=int(len(set(w))))
    res[tag] = out
    print(tag, json.dumps({k: (v if k != "R1" else {kk: vv for kk, vv in v.items() if kk != "by_decile"}) for k, v in out.items()}), flush=True)
json.dump(res, open("narrative/out_h1c_r.json", "w"), indent=1, default=str)
print(json.dumps(res["v02"]["R1"]["by_decile"], indent=0))
