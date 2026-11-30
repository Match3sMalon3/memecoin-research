"""POST HOC (not pre-registered, no verdict): split each event's 600 s log return into the part produced by
agent trades and the part produced by participant trades. Same events, statuses and ATT weights as the primary."""
import numpy as np, pandas as pd, json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
AG = 'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'; H = 600.0
ev = pd.read_parquet('ev.parquet'); ev = ev[ev.status != 'censored']
k = ev.groupby('cell').kind.nunique(); ev = ev[ev.cell.isin(k[k == 2].index)].reset_index(drop=True)
df = pd.read_parquet('/home/claude/kol/paths.parquet', columns=['mint', 'ts', 'slot', 'idx', 'w', 'R1', 'R2'])
df = df[df.mint.isin(set(ev.mint))].sort_values(['mint', 'slot', 'idx'], kind='stable'); by = {m: g for m, g in df.groupby('mint')}
ra, rp = [], []
for r in ev.itertuples():
    g = by[r.mint]; sl = g.slot.to_numpy(); ts = g.ts.to_numpy(float); lp = np.log(g.R1.to_numpy() / g.R2.to_numpy()); ag = g.w.to_numpy() == AG
    i = np.searchsorted(sl, r.b, 'right') - 1; j = np.searchsorted(ts, ts[i] + H, 'right') - 1
    d = np.diff(lp[i:j + 1]); a = ag[i + 1:j + 1]
    ra.append(float(d[a].sum())); rp.append(float(d[~a].sum()))
ev['R_agent'] = ra; ev['R_part'] = rp
T = (ev.kind == 'agent_rise').to_numpy(); cell = pd.factorize(ev.cell)[0]
nt = np.bincount(cell, T); nc = np.bincount(cell, ~T); w = np.where(T, 1.0, nt[cell] / nc[cell])
out = {}
for col in ('R', 'R_agent', 'R_part'):
    x = ev[col].to_numpy(); out[col] = dict(agent_rise=float((x[T] * w[T]).sum() / w[T].sum()), control=float((x[~T] * w[~T]).sum() / w[~T].sum()))
    out[col]['difference'] = out[col]['agent_rise'] - out[col]['control']
print(json.dumps({k: {a: round(b, 3) for a, b in v.items()} for k, v in out.items()}))
json.dump(out, open('posthoc_attribution.json', 'w'), indent=1)
