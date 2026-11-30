"""RC03: event-level and buyer-level price-path outcomes (spec v1). Writes ev.parquet and buys.parquet.
Outcome columns are written here; balance (buyer gate) is computed in analyze.py before outcomes are read."""
import numpy as np, pandas as pd, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rc02'))
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rc02'))
from analyze import load                                  # RC02 events with A2 cells, odd hours, mixed excluded
AGENT = 'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'; H = 600.0; N = 25
P = os.environ.get('PATHS_PARQUET', '../data/derived/oct15/paths.parquet')
C = os.environ.get('COMPLETIONS_PARQUET', '../data/derived/oct15/completions.parquet')
ev = load(N); ev = ev[ev.kind.isin(['agent_rise', 'control'])].reset_index(drop=True)
df = pd.read_parquet(P, columns=['mint', 'ts', 'slot', 'idx', 'w', 'is_buy', 'sol', 'R1', 'R2'])
DATA_END = df.ts.max()
df = df.sort_values(['ts', 'slot', 'idx'], kind='stable')
df['w_prior_trades_day'] = df.groupby('w').cumcount()           # wallet's earlier trades that day, all coins
df = df[df.mint.isin(set(ev.mint))].sort_values(['mint', 'slot', 'idx'], kind='stable')
comp = pd.read_parquet(C).set_index('mint')['complete_ts'].to_dict()

def path_stats(lp, ts, i, t0, cts):
    """entry = state after trade i at time t0; returns R, MAE, recovered (None if never below), status"""
    if t0 + H > DATA_END: return np.nan, np.nan, np.nan, 'censored'
    j = np.searchsorted(ts, t0 + H, 'right') - 1
    seg = lp[i:j + 1] - lp[i]
    if j == i:
        st = 'graduated' if (cts is not None and cts <= t0 + H) else 'inactive'
        return 0.0, 0.0, np.nan, st
    st = 'graduated' if (cts is not None and cts <= t0 + H and j == len(ts) - 1) else 'ok'
    below = np.flatnonzero(seg < 0)
    rec = np.nan if len(below) == 0 else float((seg[below[0]:] >= 0).any())
    return float(seg[-1]), float(min(0.0, seg.min())), rec, st

E, B = [], []
by = {m: g for m, g in df.groupby('mint', sort=False)}
for r in ev.itertuples():
    g = by[r.mint]; sl = g.slot.to_numpy(); ts = g.ts.to_numpy(float)
    lp = np.log(g.R1.to_numpy(float) / g.R2.to_numpy(float)); w = g.w.to_numpy(); buy = g.is_buy.to_numpy()
    sol = g.sol.to_numpy(float); prior = g.w_prior_trades_day.to_numpy(); cts = comp.get(r.mint)
    i = np.searchsorted(sl, r.b, 'right') - 1                       # last trade in block b
    R, mae, rec, st = path_stats(lp, ts, i, ts[i], cts)
    E.append(dict(mint=r.mint, hour=r.hour, cell=r.cell, b=r.b, kind=r.kind, R=R, MAE=mae, recovered=rec, status=st))
    r0, r1 = np.searchsorted(sl, r.b, 'right'), np.searchsorted(sl, r.b + N, 'right')
    seen = set(w[:r0])
    bi = [k for k in range(r0, r1) if buy[k] and w[k] != AGENT]
    for k in bi:
        Rb, maeb, recb, stb = path_stats(lp, ts, k, ts[k], cts)
        B.append(dict(mint=r.mint, hour=r.hour, cell=r.cell, b=r.b, kind=r.kind, n_event_buys=len(bi),
                      x_size=sol[k], x_delay=int(sl[k] - r.b), x_repeat=int(w[k] in seen), x_experience=int(prior[k]),
                      R=Rb, MAE=maeb, recovered=recb, status=stb))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)))
pd.DataFrame(E).to_parquet(os.path.join(out, 'ev.parquet')); pd.DataFrame(B).to_parquet(os.path.join(out, 'buys.parquet'))
e = pd.DataFrame(E); b = pd.DataFrame(B)
print('events', e.groupby(['kind', 'status']).size().to_dict()); print('buys', b.groupby(['kind', 'status']).size().to_dict())
