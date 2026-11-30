"""DECAY-1 exactly as pre-registered in docs/LT-cycle1-spec.md §1 (commit add7f59)."""
import json, numpy as np, pandas as pd, duckdb
from lab.decay import walk_forward, page_hinkley, psi, incremental_by_day, obsolescence
SRC = "/home/claude/ext_data/loopholetape/data/launches/*.parquet"
REP = ["f10_rep_n", "f10_rep_rug", "f10_rep_grad"]; OWN = ["f10_dev_share", "f10_insider_share", "f10_bundle_wallets"]
DEM = ["f10_n_buys", "f10_rs"]; EXTRA = ["dev_buy_sol"]; FEAT = REP + OWN + DEM + EXTRA
df = duckdb.sql(f"""select mint, t0, graduated, {', '.join(FEAT)} from '{SRC}'
  where quote_asset='sol' and mayhem=0 and decoder_complete=1 and features_basis='tape_replay' and create_lag_s<=1
    and (f10_rs < 80 or f10_rs is null)""").df()   # amendment A1 (D20)
n_all = len(df); n_null = int(df.graduated.isna().sum())
df = df[df.graduated.notna()].copy(); df["graduated"] = df.graduated.astype(int)
df["day"] = pd.to_datetime(df.t0, unit="s", utc=True).dt.strftime("%Y-%m-%d")
import sys
GAP = int(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else 0
SUF = f"_gap{GAP}" if GAP else ""
w = walk_forward(df, "day", "graduated", FEAT, train_days=7, gap_days=GAP)
w["i"] = np.arange(len(w))
slope = np.polyfit(w.i, w.auc_frozen, 1)[0]
rng = np.random.default_rng(1); bl = 7; bs = []
idx = np.arange(len(w))
for _ in range(2000):
    starts = rng.integers(0, len(w) - bl + 1, int(np.ceil(len(w) / bl)))
    j = np.concatenate([idx[s:s + bl] for s in starts])[:len(w)]
    bs.append(np.polyfit(w.i.values[j], w.auc_frozen.values[j], 1)[0])
lo, hi = np.percentile(bs, [2.5, 97.5])
verdict = "decay supported" if hi < 0 else "disproved (frozen AUC rises)" if lo > 0 else "inconclusive"
ph = page_hinkley(w.auc_frozen.values, delta=0.005, lam=0.05)
groups = {"reputation": REP, "ownership": OWN, "demand": DEM}
obs = {}
for g, cols in groups.items():
    base = [c for c in FEAT if c not in cols]
    inc = incremental_by_day(df, "day", "graduated", base, cols, B=200, gap_days=GAP)
    d, state = obsolescence(inc, k=3)
    obs[g] = dict(obsolete_day=d, mean_delta_auc=round(float(inc.delta_auc.mean()), 4),
                  days_ci_above_0=int((inc.lo > 0).sum()), days=len(inc),
                  first_week=round(float(inc.delta_auc.head(7).mean()), 4), last_week=round(float(inc.delta_auc.tail(7).mean()), 4))
    inc.to_csv(f"lab/out_decay1_inc_{g}{SUF}.csv", index=False)
days = sorted(df.day.unique()); wk = {k: days[k * 7:(k + 1) * 7] for k in range(len(days) // 7 + 1) if days[k * 7:(k + 1) * 7]}
psi_tab = {f: [round(psi(df[df.day.isin(wk[0])][f], df[df.day.isin(wk[k])][f]), 3) for k in sorted(wk) if k > 0] for f in FEAT}
w.to_csv(f"lab/out_decay1_daily{SUF}.csv", index=False)
res = dict(n_classic_rows=n_all, n_null_graduated=n_null, n_used=len(df), days=len(days), base_rate=round(float(df.graduated.mean()), 4),
           test_days=len(w), auc_frozen_first7=round(float(w.auc_frozen.head(7).mean()), 4),
           auc_frozen_last7=round(float(w.auc_frozen.tail(7).mean()), 4),
           auc_trailing_mean=round(float(w.auc_trailing.mean()), 4), auc_frozen_mean=round(float(w.auc_frozen.mean()), 4),
           gap_trailing_minus_frozen=round(float((w.auc_trailing - w.auc_frozen).mean()), 4),
           D1_slope_per_day=round(float(slope), 5), D1_ci=[round(lo, 5), round(hi, 5)], D1_verdict=verdict,
           page_hinkley_alarm_days=[w.day.iloc[a] for a in ph], D2=obs, psi_week1_vs_later=psi_tab,
           base_rate_by_week=[round(float(df[df.day.isin(wk[k])].graduated.mean()), 4) for k in sorted(wk)])
json.dump(res, open(f"lab/out_decay1{SUF}.json", "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "psi_week1_vs_later"}, indent=1))
print("PSI", psi_tab)
