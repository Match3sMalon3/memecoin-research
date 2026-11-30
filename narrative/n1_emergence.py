"""N1 (amendment A2, commit cef008d): at founder t0 + 60 s, predict whether a new classic founder starts a
substantial family (>= 4 further v0.2 classic members within 6 h). Walk-forward, 7-day training, 1-day gap."""
import json, numpy as np, pandas as pd, duckdb
from lab.decay import walk_forward, incremental_by_day, obsolescence, page_hinkley_calibrated, _auc
LT = "/home/claude/ext_data/loopholetape/data"
BURN = pd.Timestamp("2026-09-29", tz="UTC").timestamp()
L = duckdb.sql(f"select mint, t0, name, symbol, (quote_asset='sol' and mayhem=0 and decoder_complete=1) classic from '{LT}/launches/*.parquet'").df()
import sys
DIST = "--distinctive" in sys.argv   # amendment A3
fam = pd.read_parquet("narrative/lt_families_v02.parquet", columns=["mint", "family_id", "rank_in_family", "keys"])
f = fam.merge(L, on="mint")
cl = f[f.classic.fillna(False) & f.family_id.notna()].copy(); cl["family_id"] = cl.family_id.astype(int)
fo = cl[(cl.rank_in_family == 1) & (cl.t0 >= BURN) & (cl.t0 <= L.t0.max() - 6 * 3600)].copy()
if DIST:
    from wordfreq import zipf_frequency
    def distinctive(k):
        ks = [x for x in str(k).split("|") if x]
        return bool(ks) and all(len(x) >= 6 and zipf_frequency(x, "en") < 2.0 for x in ks)
    fo = fo[fo["keys"].map(distinctive)].copy()
mem = cl[cl.rank_in_family > 1][["family_id", "t0"]]
j = fo[["family_id", "t0"]].merge(mem, on="family_id", suffixes=("", "_m"))
j = j[(j.t0_m > j.t0) & (j.t0_m <= j.t0 + 6 * 3600)].groupby("family_id").size()
fo["y"] = (fo.family_id.map(j).fillna(0) >= 4).astype(int)
S = duckdb.sql(f"""select mint, age_s, f_rs, f_n_buys, f_insider_share, f_bundle_wallets, f_dev_share, f_rep_n, f_rep_rug, f_rep_grad
                  from '{LT}/features/*.parquet' where age_s <= 60""").df()
S = S.sort_values("age_s").drop_duplicates("mint", keep="last")
fo = fo.merge(S, on="mint", how="left")
nm = fo.name.fillna(""); sy = fo.symbol.fillna("")
fo["name_len"] = nm.str.len(); fo["name_words"] = nm.str.split().str.len(); fo["name_caps"] = (nm == nm.str.upper()).astype(int)
fo["name_digit"] = nm.str.contains(r"\d").astype(int); fo["sym_len"] = sy.str.len()
fo["hour"] = pd.to_datetime(fo.t0, unit="s", utc=True).dt.hour
Lc = L[L.classic.fillna(False)].t0.sort_values().values
fo["prior_1h"] = np.searchsorted(Lc, fo.t0.values, "left") - np.searchsorted(Lc, fo.t0.values - 3600, "left")
fo["day"] = pd.to_datetime(fo.t0, unit="s", utc=True).dt.strftime("%Y-%m-%d")
G = dict(demand=["f_rs", "f_n_buys"], ownership=["f_insider_share", "f_bundle_wallets", "f_dev_share"],
         reputation=["f_rep_n", "f_rep_rug", "f_rep_grad"], name=["name_len", "name_words", "name_caps", "name_digit", "sym_len"],
         context=["hour", "prior_1h"])
ALL = sum(G.values(), [])
w = walk_forward(fo, "day", "y", ALL, train_days=7, gap_days=1)
rng = np.random.default_rng(1); a = w.auc_trailing.dropna().values
bs = [a[rng.integers(0, len(a), len(a))].mean() for _ in range(2000)]; lo, hi = np.percentile(bs, [2.5, 97.5])
verdict = ("predictive information exists" if lo > 0.55 else "absent" if hi < 0.55 else "inconclusive")
inc = {}
for g, cols in G.items():
    d = incremental_by_day(fo, "day", "y", [c for c in ALL if c not in cols], cols, B=200, gap_days=1)
    day_, _ = obsolescence(d, k=3)
    inc[g] = dict(mean_delta_auc=round(float(d.delta_auc.mean()), 4), days_ci_above_0=int((d.lo > 0).sum()), days=len(d), obsolete_day=day_)
res = dict(founders=len(fo), positives=int(fo.y.sum()), base_rate=round(float(fo.y.mean()), 4), snapshot_missing=int(fo.f_rs.isna().sum()),
           test_days=len(w), mean_daily_auc_trailing=round(float(a.mean()), 4), ci=[round(lo, 4), round(hi, 4)], verdict=verdict,
           mean_daily_auc_frozen=round(float(w.auc_frozen.mean()), 4),
           decay_alarms=[w.day.iloc[i] for i in page_hinkley_calibrated(w.auc_trailing.values)], group_increments=inc,
           single_feature_auc={c: round(float(_auc(fo.y.values, fo[c].fillna(-1).values)), 3) for c in ALL})
json.dump(res, open("narrative/out_n1" + ("_distinctive" if DIST else "") + ".json", "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
