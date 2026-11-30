"""RC05 (spec v1). python3 run.py even -> acceptance rates and engine status counts only
                    python3 run.py odd  -> outcomes for all policies (rc05_odd.parquet, rc05_summary.json)"""
import numpy as np, pandas as pd, pickle, json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'rc04'))
import engine as en
MODE = sys.argv[1]
toks, _ = pickle.load(open(os.path.join(HERE, '..', 'rc01', 'toks_rc01.pkl'), 'rb'))
P3 = pd.read_parquet('/home/claude/upstream_r3/paths_r3.parquet', columns=['mint', 'R3'])
r3 = {m: g.R3.to_numpy(float) for m, g in P3.groupby('mint', sort=False)}
pool_df = pd.read_parquet('/home/claude/upstream_r3/pool_states.parquet')
pools = {m: dict(slot=g.slot.to_numpy(), coin=g.coin_res.to_numpy(float) / 1e6, quote=g.quote_res.to_numpy(float) / 1e9) for m, g in pool_df.groupby('mint')}
R4 = os.path.join(HERE, '..', 'rc04')
fr = pd.read_csv(os.path.join(R4, 'failure_rates.csv')); PF = {(r.side, bool(r.agent_coin), int(r.vt)): float(r.p_slip) for r in fr.itertuples()}
cuts = json.load(open(os.path.join(R4, 'failure_rates_meta.json')))['vol_tertile_cuts']
lat_ws = np.clip(np.load(os.path.join(R4, 'latency_two_conn_random.npy')), 0, None)
MACQ = ([0.0, 0.10, 0.50, 0.90, 0.99], [0.0, 0.69, 1.64, 13.19, 19.53])
CFGS = {'primary': en.Cfg(lambda r, n: r.choice(lat_ws, n)), 'mac_dist': en.Cfg(lambda r, n: np.interp(r.uniform(0, .99, n), *MACQ)),
        'no_stochastic_failures': en.Cfg(lambda r, n: r.choice(lat_ws, n), failures=False),
        'capped_hypothetical': en.Cfg(lambda r, n: r.choice(lat_ws, n), liquidity='capped')}
def vt_fn(t):
    lp = np.log(t['R1'] / t['R2']); d = np.diff(lp, prepend=lp[0]); bk = t['slot'] // 50
    s = pd.Series(d).groupby(bk).std().fillna(0.0); tert = {int(b): (0 if v < cuts[0] else 1 if v < cuts[1] else 2) for b, v in s.items()}
    return lambda E: tert.get(int(E) // 50, 0)

rng = np.random.default_rng(20261130); cands = []
for ci, t in enumerate(toks):                                    # one decision trade per coin; draw for every coin so the draw is hour-independent
    w = np.flatnonzero((t['age'] >= 120) & (t['age'] < 600))
    if len(w) == 0: continue
    k = int(rng.choice(w))
    if (t['hour'] % 2 == 0) != (MODE == 'even'): continue
    ag = t['agent']; M = bool(ag[:k + 1].any())                # information up to and including k only
    lp = np.log(t['R1'] / t['R2']); d = np.abs(np.diff(lp, prepend=lp[0]))
    lo = np.searchsorted(t['slot'], t['slot'][k] - 50, 'right'); win = slice(lo, k + 1)
    tot = d[win].sum(); D = float(d[win][ag[win]].sum() / tot) if tot > 0 else 0.0
    assert lo <= k + 1
    cands.append(dict(ci=ci, k=k, mint=t['mint'], hour=t['hour'], M=M, D=D))
C = pd.DataFrame(cands)
print(MODE, 'candidates', len(C), 'exposed share', round(C.M.mean(), 3), 'P1 accept', round(1 - C.M.mean(), 3), 'P2 accept', round((C.D < 0.5).mean(), 3), flush=True)
coins = {}
def coin(ci):
    if ci not in coins:
        t = dict(toks[ci]); t['R3'] = r3[t['mint']]
        coins[ci] = en.Coin(t, pools.get(t['mint']), vt_fn(t), PF, bool(t['mayhem']))
    return coins[ci]
if MODE == 'even':
    st = {}
    for n, c in enumerate(C.itertuples()):
        o = en.run_position(coin(c.ci), c.k, 7000 + n, CFGS['primary'], None)['X2']; st[o['status']] = st.get(o['status'], 0) + 1
    print('engine status counts (even, X2):', st); sys.exit()
rows = []
for name, cfg in CFGS.items():
    for n, c in enumerate(C.itertuples()):
        o = en.run_position(coin(c.ci), c.k, 9000 + n, cfg, None)['X2']
        rows.append(dict(cfg=name, mint=c.mint, hour=c.hour, M=c.M, D=c.D, net=o['net'], status=o['status'], dur=o['dur'],
                         entry_attempts=o['entry_attempts'], exit_attempts=o.get('exit_attempts', 0), unsold=o.get('unsold_tokens', 0.0)))
    print('done', name, flush=True)
pd.DataFrame(rows).to_parquet(os.path.join(HERE, 'rc05_odd.parquet'))
