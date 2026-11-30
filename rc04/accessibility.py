"""RC04-A measurement (spec v1 + A1). All 15 Oct agent_rise events (RC02 N=25), all hours."""
import numpy as np, pandas as pd, json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
SLOT_S = 0.2163; STAKE = 0.5; FEE = 0.0125; TXC = 0.001; H = 600.0
S = STAKE * (1 - FEE)
TAUS = [0, 0.5, 1.6, 5, 13.2, 30]; EXECS = [2, 5]
rng = np.random.default_rng(20261130)
lat_ws = np.clip(np.load(os.path.join(HERE, 'latency_two_conn_random.npy')), 0, None)
MAC_Q = ([0.10, 0.50, 0.90, 0.99], [0.69, 1.64, 13.19, 19.53])
def mac_draw(n):
    u = rng.uniform(0.0, 0.99, n); return np.interp(u, [0.0] + MAC_Q[0], [0.0] + MAC_Q[1])
blk = lambda sec: int(math.ceil(sec / SLOT_S))

ev = pd.read_parquet(os.path.join(HERE, '..', 'rc02', 'events_N25.parquet')); ev = ev[ev.kind == 'agent_rise'].reset_index(drop=True)
P = pd.read_parquet(os.environ.get('PATHS_R3', '/home/claude/upstream_r3/paths_r3.parquet'),
                    columns=['mint', 'ts', 'slot', 'seq', 'R1', 'R2', 'R3'])
P = P[P.mint.isin(set(ev.mint))]
comp = pd.read_parquet(os.environ.get('COMPLETIONS_PARQUET', '/home/claude/kol/completions.parquet')).set_index('mint')['complete_slot'].to_dict()
DATA_END = int(pd.read_parquet('/home/claude/kol/paths.parquet', columns=['slot']).slot.max())
by = {m: g for m, g in P.groupby('mint', sort=False)}

def values(R1, R2, R3, T):
    q = (R1 + S) * T / R2                                  # quote with our own position's impact (RC01 v1.1)
    cap = R3 + S                                           # real SOL the curve could pay (incl. our own SOL)
    capped = np.minimum(q, cap) * (1 - FEE) - TXC
    fails = np.where(q <= cap, q * (1 - FEE) - TXC, 0.0)   # sale impossible at that state
    return capped, fails

rows = []; decay = []
w_ws = rng.choice(lat_ws, len(ev)); w_mac = mac_draw(len(ev))
for n, r in enumerate(ev.itertuples()):
    g = by[r.mint]; sl = g.slot.to_numpy(); ts = g.ts.to_numpy(float)
    R1, R2, R3 = g.R1.to_numpy(float), g.R2.to_numpy(float), g.R3.to_numpy(float); cs = comp.get(r.mint)
    ip = np.searchsorted(sl, r.b - 10, 'right') - 1
    if ip < 0: continue
    T = R2[ip] * S / (R1[ip] + S)
    vc, vf = values(R1, R2, R3, T)
    def at(E):
        x = np.searchsorted(sl, E, 'right') - 1
        st = 'censored' if E > DATA_END else ('graduated' if cs is not None and cs <= E else 'ok')
        return x, st
    ib = np.searchsorted(sl, r.b, 'right') - 1
    ih = np.searchsorted(ts, ts[ib] + H, 'right') - 1
    hold_grad = cs is not None and ih == len(sl) - 1 and cs <= sl[ih] + 1
    base = dict(mint=r.mint, hour=r.hour, b=r.b, pre_c=vc[ip], pre_f=vf[ip], peak_c=vc[ib], peak_f=vf[ib],
                hold_c=vc[ih], hold_f=vf[ih], hold_grad=hold_grad)
    scen = {f'tau{t}_x{e}': blk(t) + e for t in TAUS for e in EXECS}
    scen['ws_dist_x2'] = blk(w_ws[n]) + 2; scen['mac_dist_x2'] = blk(w_mac[n]) + 2
    for name, k in scen.items():
        x, st = at(r.b + k); xi, _ = at(r.b + k - (2 if name.endswith('x2') else 5))   # information time = before execution blocks
        base[f'{name}_c'] = vc[x]; base[f'{name}_f'] = vf[x]; base[f'{name}_st'] = st
        base[f'{name}_info_rev'] = bool(vc[xi] <= vc[ip])
    rows.append(base)
    if n % 4 == 0:                                         # decay curve on a quarter of events (fixed rule)
        ks = np.arange(0, 151); xs = np.searchsorted(sl, r.b + ks, 'right') - 1
        decay.append((vc[xs] - vc[ip]) / STAKE)
D = pd.DataFrame(rows)
D.to_parquet(os.path.join(HERE, 'accessibility_rows.parquet'))
np.save(os.path.join(HERE, 'decay_curve_median.npy'), np.median(np.array(decay), axis=0))
print('events', len(D), 'coins', D.mint.nunique())
