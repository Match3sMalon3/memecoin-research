import numpy as np, pandas as pd, json
import engine as en
D = pd.read_parquet('rc04b_odd.parquet'); DELTA = 0.0125; rng = np.random.default_rng(11)
def cat(lo, hi):
    return 'meaningful improvement' if lo > DELTA else 'positive but small' if lo > 0 else 'rejected' if hi < DELTA else 'inconclusive'
def boot(x, coin):
    c = pd.factorize(coin)[0]; n = c.max() + 1; bs = []
    for _ in range(2000):
        m = np.bincount(rng.integers(0, n, n), minlength=n)[c]; bs.append((x * m).sum() / m.sum())
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
out = {}
for (cfg, es), g in D.groupby(['cfg', 'entry_set']):
    w = g.pivot_table(index=['pos', 'mint', 'hour'], columns='exit', values='net').reset_index()
    r = dict(n=len(w), no_entry=int((g[(g.exit == 'X1')].status == 'no_entry').sum()))
    for x in ('X1', 'X2', 'X3', 'X4', 'X5'):
        v = w[x].to_numpy(); lo, hi = boot(v, w.mint)
        sts = g[g.exit == x].status.value_counts().to_dict()
        r[x] = dict(net_mean=float(v.mean()), ci=[lo, hi], p_loss=float((v < 0).mean()), p10=float(np.percentile(v, 10)),
                    worst1pct=float(np.percentile(v, 1)), status=sts,
                    unsold_positions=int((g[(g.exit == x)].status == 'terminal_unsold').sum()))
    for b in ('X2', 'X5', 'X1', 'X3'):
        d = (w.X4 - w[b]).to_numpy(); lo, hi = boot(d, w.mint)
        r[f'X4-{b}'] = dict(mean=float(d.mean()), ci=[lo, hi], category=cat(lo, hi))
    x4 = g[g.exit == 'X4']; r['X4_fired_share'] = float(x4.fired.mean())
    out[f'{cfg}|{es}'] = r
# fragility and duration-matched null, primary config
for es in ('E0', 'ER'):
    g = D[(D.cfg == 'primary_ws') & (D.entry_set == es)]; w = g.pivot_table(index=['pos', 'mint', 'hour'], columns='exit', values='net').reset_index()
    d = (w.X4 - w.X2).to_numpy(); o = np.sort(d)[::-1]; hrs = w.hour.to_numpy()
    out[f'fragility_X4-X2|{es}'] = dict(all=float(d.mean()), top1=float(o[int(np.ceil(.01 * len(o))):].mean()), top5=float(o[int(np.ceil(.05 * len(o))):].mean()),
        leave_out=[float(d[~np.isin(hrs, b)].mean()) for b in ((1, 3, 5), (7, 9), (11, 13), (15, 17, 19))])
json.dump(out, open('rc04b_summary.json', 'w'), indent=1, default=str)
f = lambda v: f"{v['mean']:+.4f} [{v['ci'][0]:+.4f},{v['ci'][1]:+.4f}] {v['category']}"
for k, r in out.items():
    if k.startswith('fragility'): print(k, {a: (round(b, 4) if isinstance(b, float) else [round(x, 4) for x in b]) for a, b in r.items()}); continue
    print(f"{k:34} n={r['n']:5} X4 abs {r['X4']['net_mean']:+.4f} [{r['X4']['ci'][0]:+.4f},{r['X4']['ci'][1]:+.4f}] | X2 abs {r['X2']['net_mean']:+.4f} | X4-X2 {f(r['X4-X2'])} | X4-X5 {f(r['X4-X5'])} | X4-X1 {r['X4-X1']['mean']:+.4f} | fired {r['X4_fired_share']:.2f}")
