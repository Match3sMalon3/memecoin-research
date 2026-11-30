"""Infrastructure run of the launch-selection lab on loopholetape (corrected population, amendment A1).
No verdict: demonstrates blind walk-forward decisions, outcome release after day close, and the decay monitor."""
import json, numpy as np, pandas as pd, duckdb
from lab.selection_lab import SelectionLab, NoTrade, AvoidRuggers, TrailingLogit
F = ["f10_rep_n", "f10_rep_rug", "f10_rep_grad", "f10_dev_share", "f10_insider_share", "f10_bundle_wallets",
     "f10_n_buys", "f10_rs", "dev_buy_sol"]
L = duckdb.sql(f"""select mint, t0, graduated, rugged, peak_rs, {', '.join(F)} from '/home/claude/ext_data/loopholetape/data/launches/*.parquet'
  where quote_asset='sol' and mayhem=0 and decoder_complete=1 and features_basis='tape_replay' and create_lag_s<=1
  and (f10_rs < 80 or f10_rs is null)""").df()
fam = pd.read_parquet("narrative/lt_families_v02.parquet", columns=["mint", "rank_in_family", "family_n_prior_3600s"])
L = L.merge(fam, on="mint", how="left")
L["fam_rank_log"] = np.log(L.rank_in_family.fillna(1)); L["fam_prior_1h"] = L.family_n_prior_3600s.fillna(0)
L["day"] = pd.to_datetime(L.t0, unit="s", utc=True).dt.strftime("%Y-%m-%d")
lab = SelectionLab(L)
out = {}
for p in (NoTrade(), AvoidRuggers(), TrailingLogit(F, q=0.02), TrailingLogit(F + ["fam_rank_log", "fam_prior_1h"], q=0.02)):
    r, alarms = lab.run(p)
    nm = p.name + ("+family" if isinstance(p, TrailingLogit) and "fam_rank_log" in p.f else "")
    r.to_csv(f"lab/out_selection_{nm}.csv", index=False)
    out[nm] = dict(days=len(r), selected=int(r.selected.sum()), mean_selected_rate=round(float(np.nanmean(r.selected_rate)), 4),
                   mean_base_rate=round(float(r.base_rate.mean()), 4), median_lift=round(float(np.nanmedian(r.lift)), 2),
                   decay_alarms=alarms)
json.dump(dict(label="infrastructure run, no verdict; graduation is not profit", results=out), open("lab/out_selection_lt.json", "w"), indent=1)
print(json.dumps(out, indent=1))
