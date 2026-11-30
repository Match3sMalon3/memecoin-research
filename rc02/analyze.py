"""RC02 analysis (spec v1 + A1). Usage: python3 analyze.py balance | outcomes
'balance' reads no outcome column and writes balance.json (comparability gate). 'outcomes' refuses to run
until balance.json exists, and then only evaluates comparisons that passed the gate."""
import numpy as np, pandas as pd, json, sys, os
NS = (25, 10, 100); PRIMARY = 25; NPERM = NBOOT = 2000
COV = ['cov_age', 'cov_progress', 'cov_pflow', 'cov_pcount', 'cov_trend', 'cov_vol', 'cov_hhi', 'cov_liq', 'cov_agent']
COMP = {  # name: (treated kind, comparison kind, outcome, predicted sign of treated - comparison)
    'P1_agent_rise_vs_control': ('agent_rise', 'control', 'y_pbuy', +1),
    'P2_agent_rise_vs_participant_rise': ('agent_rise', 'participant_rise', 'y_ret_mean', -1),
    'S1_agent_fall_vs_control_netsell': ('agent_fall', 'control', 'y_pnetsell', None),
    'S2_participant_fall_vs_participant_rise_netsell': ('participant_fall', 'participant_rise', 'y_pnetsell', None),
}

def cells(e):
    e = e.copy()
    e['c_age'] = pd.cut(e.cov_age, [-1, 120, 600, 3600, 1e12], labels=False)
    e['c_prog'] = pd.qcut(e.cov_progress.rank(method='first'), 5, labels=False)
    e['c_flow'] = pd.qcut(e.cov_pflow.rank(method='first'), 3, labels=False)
    e['c_agent'] = pd.qcut(e.cov_agent.rank(method='first'), 3, labels=False)      # A2
    e['c_vol'] = pd.qcut(e.cov_vol.rank(method='first'), 3, labels=False)          # A2
    e['cell'] = (e.c_age.astype(str) + '|' + e.c_prog.astype(str) + '|' + e.c_flow.astype(str) + '|' + e.hour.astype(str)
                 + '|' + e.c_agent.astype(str) + '|' + e.c_vol.astype(str))
    return e

def load(N):
    e = pd.read_parquet(f'events_N{N}.parquet'); e = e[e.kind != 'mixed']
    return cells(e)[lambda x: x.hour % 2 == 1]          # outcomes and balance on odd hours only

def pair(e, t, c):
    s = e[e.kind.isin([t, c])].copy(); s['T'] = (s.kind == t).astype(int)
    ok = s.groupby('cell').T.agg(['min', 'max']); keep = ok.index[(ok['min'] == 0) & (ok['max'] == 1)]
    return s[s.cell.isin(keep)]

def smd(s):
    out = {}
    for v in COV:
        x = s[v].fillna(s[v].median())
        mt = s[s['T'] == 1].groupby('cell')[v].mean(); mc = s[s['T'] == 0].groupby('cell')[v].mean()
        diff = (mt - mc).mean()                           # equal cell weights (spec)
        sd = np.sqrt((x[s['T'] == 1].var() + x[s['T'] == 0].var()) / 2)
        out[v] = float(diff / sd) if sd > 0 else 0.0
    return out

def att(s, y):
    g = s.groupby(['cell', 'T'])[y].mean().unstack(); n = s[s['T'] == 1].groupby('cell').size()
    g = g.dropna(); n = n.reindex(g.index)
    return float(((g[1] - g[0]) * n).sum() / n.sum())

if __name__ == '__main__' and sys.argv[1] == 'balance':
    res = {}
    for N in NS:
        e = load(N)
        for name, (t, c, y, sign) in COMP.items():
            s = pair(e, t, c); b = smd(s)
            res[f'{name}|N{N}'] = dict(n_treated=int(s['T'].sum()), n_comparison=int((1 - s['T']).sum()), cells=int(s.cell.nunique()),
                                       smd=b, gate_pass=bool(all(abs(v) < 0.25 for v in b.values())))
    json.dump(res, open('balance.json', 'w'), indent=1)
    for k, v in res.items(): print(k, v['n_treated'], v['n_comparison'], v['cells'], 'PASS' if v['gate_pass'] else 'FAIL',
                                    {a: round(b, 2) for a, b in v['smd'].items() if abs(b) >= 0.1})
    sys.exit()

def att_np(cell, T, y, w):
    """ATT with row weights w (bootstrap multiplicities); cells need both groups present with positive weight"""
    nc = cell.max() + 1
    st = np.bincount(cell, w * T * y, nc); nt = np.bincount(cell, w * T, nc)
    sc = np.bincount(cell, w * (1 - T) * y, nc); n0 = np.bincount(cell, w * (1 - T), nc)
    ok = (nt > 0) & (n0 > 0)
    return float(((st[ok] / nt[ok] - sc[ok] / n0[ok]) * nt[ok]).sum() / nt[ok].sum())


def outcomes():
    assert sys.argv[1] == 'outcomes' and os.path.exists('balance.json'), 'run balance first'
    bal = json.load(open('balance.json')); res = {}; rng = np.random.default_rng(20261130)

    for N in NS:
        e = load(N)
        for name, (t, c, y, sign) in COMP.items():
            key = f'{name}|N{N}'
            if not bal[key]['gate_pass']:
                res[key] = dict(verdict_input='gate failed: not comparable'); print(key, 'gate failed'); continue
            s = pair(e, t, c).dropna(subset=[y]).reset_index(drop=True)
            cell = pd.factorize(s.cell)[0]; T = s['T'].to_numpy(float); yv = s[y].to_numpy(float); one = np.ones(len(s))
            obs = att_np(cell, T, yv, one)
            order = np.argsort(cell, kind='stable'); bounds = np.flatnonzero(np.diff(cell[order])) + 1
            groups = np.split(order, bounds); null = np.empty(NPERM)
            for k in range(NPERM):
                Tp = T.copy()
                for g in groups: Tp[g] = T[rng.permutation(g)]
                null[k] = att_np(cell, Tp, yv, one)
            coin = pd.factorize(s.mint)[0]; nco = coin.max() + 1; bs = np.empty(NBOOT)
            for k in range(NBOOT):
                mult = np.bincount(rng.integers(0, nco, nco), minlength=nco).astype(float)
                bs[k] = att_np(cell, T, yv, mult[coin])
            lo, hi = np.percentile(bs, [2.5, 97.5])
            p_up = float((null >= obs).mean()); p_down = float((null <= obs).mean())
            res[key] = dict(n_treated=int(T.sum()), n_comparison=int((1 - T).sum()), estimate=obs, ci95=[float(lo), float(hi)],
                            null_p05=float(np.percentile(null, 5)), null_p95=float(np.percentile(null, 95)),
                            p_one_sided=(p_up if sign == 1 else p_down if sign == -1 else None), p_upper=p_up, p_lower=p_down,
                            comparison_mean=float(yv[T == 0].mean()), treated_mean=float(yv[T == 1].mean()))
            print(key, json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in res[key].items()}), flush=True)
    json.dump(res, open('outcomes.json', 'w'), indent=1)

if __name__ == '__main__' and sys.argv[1] == 'outcomes':
    outcomes()
