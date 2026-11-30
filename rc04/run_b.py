"""RC04-B runner. python3 run_b.py even   -> X4 durations (for X5) + status counts, no outcomes
                 python3 run_b.py odd    -> all exits, all configs, outcomes saved to rc04b_odd.parquet"""
import numpy as np, pandas as pd, pickle, json, sys, os, math
import engine as en
HERE = os.path.dirname(os.path.abspath(__file__)); MODE = sys.argv[1]
toks, _ = pickle.load(open(os.path.join(HERE, '..', 'rc01', 'toks_rc01.pkl'), 'rb'))
P3 = pd.read_parquet('/home/claude/upstream_r3/paths_r3.parquet', columns=['mint', 'R3'])
r3 = {m: g.R3.to_numpy(float) for m, g in P3.groupby('mint', sort=False)}
pool_df = pd.read_parquet('/home/claude/upstream_r3/pool_states.parquet')
# D17 fix: pool reserves are raw units (token base units 1e6, lamports 1e9); the curve model uses whole tokens and SOL
pools = {m: dict(slot=g.slot.to_numpy(), coin=g.coin_res.to_numpy(float) / 1e6, quote=g.quote_res.to_numpy(float) / 1e9) for m, g in pool_df.groupby('mint')}
fr = pd.read_csv(os.path.join(HERE, 'failure_rates.csv')); PF = {(r.side, bool(r.agent_coin), int(r.vt)): float(r.p_slip) for r in fr.itertuples()}
cuts = json.load(open(os.path.join(HERE, 'failure_rates_meta.json')))['vol_tertile_cuts']
lat_ws = np.clip(np.load(os.path.join(HERE, 'latency_two_conn_random.npy')), 0, None)
MACQ = ([0.0, 0.10, 0.50, 0.90, 0.99], [0.0, 0.69, 1.64, 13.19, 19.53])
D_WS = lambda rng, n: rng.choice(lat_ws, n)
D_MAC = lambda rng, n: np.interp(rng.uniform(0, 0.99, n), *MACQ)
fixed = lambda s: (lambda rng, n: np.full(n, s))

def vt_fn(t):
    lp = np.log(t['R1'] / t['R2']); d = np.diff(lp, prepend=lp[0]); bk = t['slot'] // 50
    s = pd.Series(d).groupby(bk).std().fillna(0.0); tert = {int(b): (0 if v < cuts[0] else 1 if v < cuts[1] else 2) for b, v in s.items()}
    return lambda E: tert.get(int(E) // 50, 0)

rng_e = np.random.default_rng(20261130)
positions = []                                       # (entry_set, coin_index, k, seed)
for ci, t in enumerate(toks):
    if (t['hour'] % 2 == 0) != (MODE == 'even'): continue
    a = t['age']
    m = (a >= 120) & (a < 600) & (t['in10'] >= 2.0) & (t['in10'] >= t['prev10']) & ~t['devsold']
    k = int(np.argmax(m))
    if m[k]: positions.append(('E0', ci, k))
    if t['mayhem']:
        w = np.flatnonzero((a >= 120) & (a < 600))
        if len(w): positions.append(('ER', ci, int(rng_e.choice(w))))
print(MODE, 'positions', pd.Series([p[0] for p in positions]).value_counts().to_dict(), flush=True)
coins = {}
def coin(ci):
    if ci not in coins:
        t = dict(toks[ci]); t['R3'] = r3[t['mint']]
        coins[ci] = en.Coin(t, pools.get(t['mint']), vt_fn(t), PF, bool(t['mayhem']))
    return coins[ci]

CFGS = {'primary_ws': en.Cfg(D_WS), 'mac_dist': en.Cfg(D_MAC), 'fixed_1.6s': en.Cfg(fixed(1.6)), 'fixed_13.2s': en.Cfg(fixed(13.2)),
        'exec_5_blocks': en.Cfg(D_WS, exec_blocks=5), 'start_of_block': en.Cfg(D_WS, order='start'),
        'capped_hypothetical': en.Cfg(D_WS, liquidity='capped'), 'no_stochastic_failures': en.Cfg(D_WS, failures=False)}
if MODE == 'even':
    durs = []; st = {}
    for n, (es, ci, k) in enumerate(positions):
        o = en.run_position(coin(ci), k, 1000 + n, CFGS['primary_ws'], None)
        if o['X4']['status'] != 'no_entry': durs.append(o['X4']['dur'])
        for x, r in o.items(): st[(x, r['status'])] = st.get((x, r['status']), 0) + 1
    np.save(os.path.join(HERE, 'x4_durations_even.npy'), np.array(durs))
    print('X4 durations (blocks) on even hours: n', len(durs), 'quantiles', np.percentile(durs, [10, 25, 50, 75, 90]).round(1).tolist())
    print('status counts (even, engine check):', {f'{a}|{b}': v for (a, b), v in sorted(st.items())})
    sys.exit()
x5 = np.load(os.path.join(HERE, 'x4_durations_even.npy'))
rows = []
for cname, cfg in CFGS.items():
    for n, (es, ci, k) in enumerate(positions):
        o = en.run_position(coin(ci), k, 5000 + n, cfg, x5)
        for x, r in o.items():
            rows.append(dict(cfg=cname, entry_set=es, mint=toks[ci]['mint'], hour=toks[ci]['hour'], pos=n, exit=x, **r))
    print('done', cname, flush=True)
pd.DataFrame(rows).to_parquet(os.path.join(HERE, 'rc04b_odd.parquet'))
