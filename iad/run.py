"""IAD cycle 1 outcomes and tests (spec + A1 + note N1). Engine = rc04/engine.py, primary measured-latency config."""
import os, sys, json, pickle, numpy as np, pandas as pd
sys.path.insert(0, "rc04"); import engine as en
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import roc_auc_score
toks, _ = pickle.load(open("rc01/toks_rc01.pkl", "rb"))
P3 = pd.read_parquet("/home/claude/upstream_r3/paths_r3.parquet", columns=["mint", "R3"])
r3 = {m: g.R3.to_numpy(float) for m, g in P3.groupby("mint", sort=False)}
pool_df = pd.read_parquet("/home/claude/upstream_r3/pool_states.parquet")
pools = {m: dict(slot=g.slot.to_numpy(), coin=g.coin_res.to_numpy(float) / 1e6, quote=g.quote_res.to_numpy(float) / 1e9) for m, g in pool_df.groupby("mint")}
fr = pd.read_csv("rc04/failure_rates.csv"); PF = {(r.side, bool(r.agent_coin), int(r.vt)): float(r.p_slip) for r in fr.itertuples()}
cuts = json.load(open("rc04/failure_rates_meta.json"))["vol_tertile_cuts"]
lat = np.clip(np.load("rc04/latency_two_conn_random.npy"), 0, None)
CFG = en.Cfg(lambda r, n: r.choice(lat, n))
def vt_fn(t):
    lp = np.log(t["R1"] / t["R2"]); d = np.diff(lp, prepend=lp[0]); bk = t["slot"] // 50
    s = pd.Series(d).groupby(bk).std().fillna(0.0); tert = {int(b): (0 if v < cuts[0] else 1 if v < cuts[1] else 2) for b, v in s.items()}
    return lambda E: tert.get(int(E) // 50, 0)
F = pd.read_parquet("iad/features.parquet")
out = []
for r in F.itertuples():
    t = dict(toks[r.ci]); t["R3"] = r3[t["mint"]]
    coin = en.Coin(t, pools.get(t["mint"]), vt_fn(t), PF, bool(t["mayhem"]))
    rng = np.random.default_rng(11000 + r.ci)
    ok, T, Ee, v0, ce, ae = en.enter(coin, rng, CFG, r.k)
    row = dict(ci=r.ci, entered=ok, agent_coin=bool(t["agent"].any()))
    for h in (300, 900):
        if not ok:
            row[f"net_{h}"] = -ce; row[f"status_{h}"] = "no_entry"; continue
        pr, cx, st, Ex, ax = en.liquidate(coin, np.random.default_rng(12000 + r.ci + h), CFG, T, Ee + en.blocks(h), Ee + en.blocks(h + 60))
        row[f"net_{h}"] = pr - en.STAKE - ce - cx; row[f"status_{h}"] = st
    out.append(row)
D = F.merge(pd.DataFrame(out), on="ci")
D.to_parquet("iad/outcomes.parquet", index=False)
DAY0 = 1792022400; CUT = DAY0 + 14 * 3600
CTRL = ["log_age", "log_r3", "log_price_rel"]
M1 = CTRL + ["buy_sol_60", "sell_sol_60", "buy_sol_300", "sell_sol_300", "n_trades_60", "ret_60", "ret_300"]
M2 = CTRL + ["ind_new_sol_60", "ind_rep_sol_60", "ind_new_sol_300", "ind_rep_sol_300", "ind_new_n_60", "ind_new_n_300", "agent_buy_share_60"]
M3 = M2 + ["outstanding_frac", "lpr_all", "gain_ratio", "agent_inv_share"]
M3b = M3 + ["creator_share", "early_share", "top10_share", "hhi"]
MODELS = dict(M1=M1, M2=M2, M3=M3, M3b=M3b)
rng = np.random.default_rng(1); B = 2000
res = dict(n=len(D), coverage=json.load(open("iad/coverage.json")))
for h in (300, 900):
    y = f"net_{h}"
    tr = D[D.ts < CUT]; te = D[(D.ts >= CUT) & (D.ts + h + 60 <= DAY0 + 86400)].reset_index(drop=True)
    pred, dprob = {}, {}
    for nm, cols in MODELS.items():
        lo, hi = tr[cols].quantile(0.01), tr[cols].quantile(0.99)
        Xtr = tr[cols].clip(lo, hi, axis=1); mu, sd = Xtr.mean(), Xtr.std().replace(0, 1)
        Xtr = (Xtr - mu) / sd; Xte = (te[cols].clip(lo, hi, axis=1) - mu) / sd
        pred[nm] = LinearRegression().fit(Xtr, tr[y]).predict(Xte)
        dprob[nm] = LogisticRegression(max_iter=1000).fit(Xtr, (tr[y] <= -0.125).astype(int)).predict_proba(Xte)[:, 1]
    yt = te[y].values; dn = (yt <= -0.125).astype(int)
    def ic(p, i): return spearmanr(p[i], yt[i]).correlation
    def au(p, i): return roc_auc_score(dn[i], p[i])
    def top(p, i):
        q = np.quantile(p[i], 0.8); return yt[i][p[i] >= q].mean() - yt[i].mean()
    allidx = np.arange(len(te)); r = dict(train=len(tr), test=len(te), test_mean_net=round(float(yt.mean()), 4),
                                          downside_rate=round(float(dn.mean()), 4), status=te[f"status_{h}"].value_counts().to_dict())
    for nm in MODELS:
        r[nm] = dict(ic=round(float(ic(pred[nm], allidx)), 4), auc=round(float(au(dprob[nm], allidx)), 4),
                     top20_minus_mean=round(float(top(pred[nm], allidx)), 4))
    for a, b in (("M2", "M1"), ("M3", "M2"), ("M3b", "M3")):
        bi, ba, bt = [], [], []
        for _ in range(B):
            i = rng.integers(0, len(te), len(te))
            bi.append(ic(pred[a], i) - ic(pred[b], i)); ba.append(au(dprob[a], i) - au(dprob[b], i)); bt.append(top(pred[a], i) - top(pred[b], i))
        r[f"{a}-{b}"] = dict(d_ic=round(r[a]["ic"] - r[b]["ic"], 4), d_ic_ci=np.percentile(bi, [2.5, 97.5]).round(4).tolist(),
                             d_auc=round(r[a]["auc"] - r[b]["auc"], 4), d_auc_ci=np.percentile(ba, [2.5, 97.5]).round(4).tolist(),
                             d_top20=round(float(np.mean(bt)), 4), d_top20_ci=np.percentile(bt, [2.5, 97.5]).round(4).tolist())
    x = r["M3-M2"]
    sup = (x["d_ic_ci"][0] > 0 and x["d_ic"] >= 0.02) or (x["d_auc_ci"][0] > 0 and x["d_auc"] >= 0.02)
    dis = x["d_ic_ci"][1] < 0 and x["d_auc_ci"][1] < 0
    r["verdict_M3_vs_M2"] = "incremental information supported within scope" if sup else "disproved within scope" if dis else "inconclusive"
    for g, sub in (("agent_coin", te.agent_coin.values), ("creator_holds", te.creator_holds.values == 1)):
        for flag in (True, False):
            i = np.flatnonzero(sub == flag)
            if len(i) > 50:
                r[f"desc_{g}_{flag}"] = dict(n=len(i), d_ic_M3_M2=round(float(ic(pred["M3"], i) - ic(pred["M2"], i)), 4),
                                             d_auc_M3_M2=round(float(au(dprob["M3"], i) - au(dprob["M2"], i)), 4), mean_net=round(float(yt[i].mean()), 4))
    res[f"h{h}"] = r
json.dump(res, open("iad/results.json", "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
