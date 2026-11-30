"""IAD cycle 1 features (spec docs/IAD-cycle1-spec.md, commit c2f0693). Outcome-blind: reads trades up to k only."""
import pickle, numpy as np, pandas as pd, duckdb
AGENT = "BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s"
R2_0, R1_0 = 1.073e9, 30.0
DAY0 = 1792022400
toks, _ = pickle.load(open("rc01/toks_rc01.pkl", "rb"))
duckdb.sql("SET enable_progress_bar=false")
P = duckdb.sql("select mint, ts, slot, idx, seq, w, is_buy, sol, R1, R2, R3, age, is_dev from '/home/claude/upstream_r3/paths_r3.parquet' "
               "order by mint, slot, seq").df()
G = {m: g for m, g in P.groupby("mint", sort=False)}
rng = np.random.default_rng(20261131)
rows, cov = [], dict(wallets=0, neg_wallets=0, neg_mass=0.0, pos_mass=0.0)
for ci, t in enumerate(toks):
    g = G[t["mint"]]
    assert len(g) == len(t["slot"]) and (g.slot.values == t["slot"]).all(), "alignment"   # same rows; within-slot order may differ
    cs = t["complete_slot"]
    w_ok = np.flatnonzero((t["age"] >= 120) & (t["age"] < 1800) & ((t["slot"] < cs) if cs is not None else True))
    draw = rng.random()                                   # drawn for every coin: selection independent of anything else
    if len(w_ok) == 0:
        continue
    k = int(w_ok[int(draw * len(w_ok))])
    ts = g.ts.values[:k + 1].astype(float); w = g.w.values[:k + 1]; buy = g.is_buy.values[:k + 1]; sol = g.sol.values[:k + 1]
    R1 = g.R1.values[:k + 1]; R2 = g.R2.values[:k + 1]; R3 = g.R3.values[:k + 1]; dev = g.is_dev.values[:k + 1]; sl = g.slot.values[:k + 1]
    prev = np.concatenate([[R2_0], R2[:-1]]); tok = np.abs(prev - R2)
    agent = w == AGENT
    creator_w = set(w[dev]) if dev.any() else set()
    first_slot = {}
    for j in range(k + 1):
        if buy[j] and w[j] not in first_slot:
            first_slot[w[j]] = sl[j]
    early = {x for x, s0 in first_slot.items() if s0 <= sl[0] + 2 and x != AGENT and x not in creator_w}
    indep = np.array([(not a) and (x not in creator_w) and (x not in early) for x, a in zip(w, agent)])
    first_buy_idx = {}
    for j in range(k + 1):
        if buy[j] and w[j] not in first_buy_idx:
            first_buy_idx[w[j]] = j
    is_new = np.array([buy[j] and first_buy_idx.get(w[j]) == j for j in range(k + 1)])
    tk = ts[k]; f = dict(ci=ci, mint=t["mint"], k=k, ts=tk, hour=int((tk - DAY0) // 3600), age=float(t["age"][k]),
                         log_age=np.log(max(t["age"][k], 1)), log_r3=np.log1p(R3[k]),
                         log_price_rel=np.log((R1[k] / R2[k]) / (R1_0 / R2_0)))
    for W in (60, 300):
        m = ts > tk - W
        f[f"buy_sol_{W}"] = sol[m & buy].sum(); f[f"sell_sol_{W}"] = sol[m & ~buy].sum()
        f[f"ind_new_sol_{W}"] = sol[m & buy & indep & is_new].sum(); f[f"ind_rep_sol_{W}"] = sol[m & buy & indep & ~is_new].sum()
        f[f"ind_new_n_{W}"] = len(set(w[m & buy & indep & is_new]))
        j0 = np.searchsorted(ts, tk - W, "right"); j0 = max(j0 - 1, 0)
        f[f"ret_{W}"] = np.log((R1[k] / R2[k]) / (R1[j0] / R2[j0]))
    m60 = ts > tk - 60
    f["n_trades_60"] = int(m60.sum())
    bs = sol[m60 & buy].sum(); f["agent_buy_share_60"] = sol[m60 & buy & agent].sum() / bs if bs > 0 else 0.0
    inv, spent, got = {}, {}, {}
    for j in range(k + 1):
        if agent[j]:
            continue
        x = w[j]; inv[x] = inv.get(x, 0.0) + (tok[j] if buy[j] else -tok[j])
        if buy[j]:
            spent[x] = spent.get(x, 0.0) + sol[j]; got[x] = got.get(x, 0.0) + tok[j]
    vals = np.array(list(inv.values())); neg = vals < -1e-6
    cov["wallets"] += len(vals); cov["neg_wallets"] += int(neg.sum()); cov["neg_mass"] += float(-vals[neg].sum()); cov["pos_mass"] += float(vals[~neg].sum())
    invc = {x: max(v, 0.0) for x, v in inv.items()}
    sold_from_curve = R2_0 - R2[k]
    tot = sum(invc.values()) or 1.0
    cr = sum(invc.get(x, 0.0) for x in creator_w); ea = sum(invc.get(x, 0.0) for x in early)
    f["creator_share"] = min(cr / tot, 1.0)          # M3b: bounded, unreliable (A1)
    f["early_share"] = min(ea / tot, 1.0)
    sh = np.sort(np.array(list(invc.values())) / tot)[::-1]
    f["top10_share"] = float(sh[:10].sum()); f["hhi"] = float((sh ** 2).sum())
    p = R1[k] / R2[k]
    ag_tok = float(np.where(buy & agent, tok, 0).sum() - np.where(~buy & agent, tok, 0).sum())
    ag_sol = float(np.where(buy & agent, sol, 0).sum() - np.where(~buy & agent, sol, 0).sum())
    O = max((R2_0 - R2[k]) - ag_tok, 0.0)                                   # A1: exact, wallet-free
    f["outstanding_frac"] = O / R2_0
    f["lpr_all"] = (R1[k] * O / (R2[k] + O)) / R3[k] if R3[k] > 1e-6 else 0.0
    paid = R3[k] - ag_sol
    f["gain_ratio"] = (O * p) / paid if paid > 1e-6 else 0.0
    f["agent_inv_share"] = ag_tok / (O + ag_tok) if (O + ag_tok) > 0 and ag_tok > 0 else 0.0
    f["creator_holds"] = int(cr > 0)
    rows.append(f)
F = pd.DataFrame(rows)
F.to_parquet("iad/features.parquet", index=False)
cov["neg_wallet_share"] = cov["neg_wallets"] / max(cov["wallets"], 1); cov["neg_mass_share"] = cov["neg_mass"] / max(cov["pos_mass"], 1)
pd.Series(cov).to_json("iad/coverage.json")
print(len(F), cov)
print(F.describe().T[["mean", "50%", "max"]].round(3).to_string())
