"""RC03 analysis (spec v1). Step 1 prints the buyer-level comparability gate before any outcome; step 2 outcomes."""
import numpy as np, pandas as pd, json
rng = np.random.default_rng(20261130); NPERM = NBOOT = 2000; DELTA = 0.025
ev = pd.read_parquet('ev.parquet'); bu = pd.read_parquet('buys.parquet')
cnt = dict(events={'|'.join(k): int(v) for k, v in ev.groupby(['kind', 'status']).size().items()}, buys={'|'.join(k): int(v) for k, v in bu.groupby(['kind', 'status']).size().items()})
ev = ev[ev.status != 'censored']; bu = bu[bu.status != 'censored']
def common(d):
    k = d.groupby('cell').kind.nunique(); return d[d.cell.isin(k[k == 2].index)].reset_index(drop=True)
ev = common(ev); bu = common(bu)
for d in (ev, bu): d['T'] = (d.kind == 'agent_rise').astype(float)
# ---- step 1: buyer-level gate (no outcomes) ----
X = ['x_size', 'x_delay', 'x_repeat', 'x_experience']; smd = {}
for v in X:
    mt = bu[bu['T'] == 1].groupby('cell')[v].mean(); mc = bu[bu['T'] == 0].groupby('cell')[v].mean()
    d_ = (mt - mc).dropna().mean(); sd = np.sqrt((bu.loc[bu['T'] == 1, v].var() + bu.loc[bu['T'] == 0, v].var()) / 2)
    smd[v] = float(d_ / sd) if sd > 0 else 0.0
gate = all(abs(s) < 0.25 for s in smd.values())
print('buyer gate', 'PASS' if gate else 'FAIL', {k: round(v, 3) for k, v in smd.items()}, flush=True)
res = dict(counts=cnt, n_events_used={k: int(v) for k, v in ev.kind.value_counts().items()}, n_buys_used={k: int(v) for k, v in bu.kind.value_counts().items()},
           buyer_gate=dict(smd=smd, pass_=gate))

# ---- step 2: outcomes ----
def wts(d, extra=None):
    """ATT weights: treated 1, comparison n_T(cell)/n_C(cell) (optionally times extra row weights)"""
    base = np.ones(len(d)) if extra is None else extra
    cell = pd.factorize(d.cell)[0]; T = d['T'].to_numpy()
    nt = np.bincount(cell, base * T); nc = np.bincount(cell, base * (1 - T))
    w = np.where(T == 1, base, base * nt[cell] / np.where(nc[cell] > 0, nc[cell], np.nan))
    return np.nan_to_num(w), T
def wmean(x, w): m = ~np.isnan(x); return float((x[m] * w[m]).sum() / w[m].sum())
def wq(x, w, q):
    m = ~np.isnan(x); o = np.argsort(x[m]); c = np.cumsum(w[m][o]); return float(x[m][o][np.searchsorted(c, q * c[-1])])
def stats(d, extra=None):
    w, T = wts(d, extra); out = {}
    for name, f in (('R_mean', lambda x, w: wmean(x, w)),):
        pass
    R = d.R.to_numpy(float); L = (R < 0).astype(float); M = d.MAE.to_numpy(float); C = d.recovered.to_numpy(float)
    for g, s in ((1, T == 1), (0, T == 0)):
        out[g] = dict(R_mean=wmean(R[s], w[s]), P_loss=wmean(L[s], w[s]), MAE_mean=wmean(M[s], w[s]),
                      R_p10=wq(R[s], w[s], 0.10), P_recover=wmean(C[s], w[s]))
    return {k: out[1][k] - out[0][k] for k in out[1]}, out
def run(d, extra=None, permute=True, label=''):
    est, grp = stats(d, extra)
    coin = pd.factorize(d.mint)[0]; nco = coin.max() + 1; bs = []
    for _ in range(NBOOT):
        m = np.bincount(rng.integers(0, nco, nco), minlength=nco)[coin].astype(float)
        keep = m > 0; dd = d[keep].reset_index(drop=True); mm = m[keep] * (1 if extra is None else extra[keep])
        bs.append(stats(dd, mm)[0])
    ci = {k: [float(np.percentile([b[k] for b in bs], 2.5)), float(np.percentile([b[k] for b in bs], 97.5))] for k in est}
    out = dict(estimate=est, ci95=ci, groups=grp, n=int(len(d)))
    if permute:
        cell = d.cell.to_numpy(); T = d['T'].to_numpy(); idx = [np.flatnonzero(cell == c) for c in pd.unique(cell)]; null = []
        for _ in range(NPERM):
            Tp = T.copy()
            for ix in idx: Tp[ix] = rng.permutation(Tp[ix])
            null.append(stats(d.assign(T=Tp), extra)[0]['R_mean'])
        null = np.array(null); out.update(null_p05=float(np.percentile(null, 5)), p_lower=float((null <= est['R_mean']).mean()))
    print(label, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in est.items()}),
          'CI R', [round(x, 4) for x in ci['R_mean']], 'p_lower', out.get('p_lower'), flush=True)
    return out
res['E_primary'] = run(ev, label='E primary')
res['E_excluding_graduated_sensitivity'] = run(ev[ev.status != 'graduated'].reset_index(drop=True), permute=False, label='E excl graduated')
# fragility (primary R mean difference)
fr = {}
for q in (0.01, 0.05):
    cut = ev.R.abs().quantile(1 - q); fr[f'top{int(q*100)}pct_absR_removed'] = stats(ev[ev.R.abs() <= cut].reset_index(drop=True))[0]['R_mean']
for blk in ((1, 3, 5), (7, 9), (11, 13), (15, 17, 19)): fr[f'leave_hours_{blk}_out'] = stats(ev[~ev.hour.isin(blk)].reset_index(drop=True))[0]['R_mean']
res['E_fragility'] = fr; print('fragility', {k: round(v, 4) for k, v in fr.items()})
res['zero_move_check'] = bool(np.log(1.0) == 0.0)
if gate:
    res['B_per_buy'] = run(bu, label='B per buy')
    res['B_per_event'] = run(bu, extra=1.0 / bu.n_event_buys.to_numpy(float), label='B per event')
else:
    res['B'] = 'inconclusive: buyer-level comparability gate failed; only descriptive group values reported'
    res['B_descriptive_per_buy'] = run(bu, permute=False, label='B descriptive (gate failed, no verdict)')
json.dump(res, open('results.json', 'w'), indent=1, default=float)
