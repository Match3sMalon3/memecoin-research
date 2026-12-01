"""Read-only data availability check (issue #1): can local pre-cutoff trade paths identify queue capital?
Input: paths_r3.parquet (15 Oct 2026, wallet-level trades; development data, pre-HOLDOUT-1).
Queue capital for a hypothetical decision at coin age a with latency L = SOL of other wallets' buys
(and sells) landing in (a, a+L]. Descriptive only; one day; ts resolution 1 s.
Usage: python3 -I gt/queue_capital_check.py <paths_r3.parquet> <out.json>"""
import sys, json, time, pandas as pd, numpy as np
t0 = time.process_time()
d = pd.read_parquet(sys.argv[1], columns=['mint', 'ts', 'slot', 'seq', 'w', 'is_buy', 'sol', 'age'])
res = {'rows': len(d), 'mints': int(d.mint.nunique()),
       'slot_decreases_under_seq_order': int((d.sort_values(['mint', 'seq']).groupby('mint').slot.diff() < 0).sum())}
for scope in ('all', 'active'):
    for dec in (0, 10, 60, 300):
        alive = d[d.age <= dec].mint.unique()
        if scope == 'active':
            pre = d[(d.age > max(dec - 10, -1)) & (d.age <= dec) & d.is_buy].groupby('mint').sol.sum()
            alive = pre[pre >= 1].index
        for lat in (1, 2, 5):
            w = d[(d.age > dec) & (d.age <= dec + lat) & d.mint.isin(alive)]
            g = w.assign(b=np.where(w.is_buy, w.sol, 0.0), s=np.where(~w.is_buy, w.sol, 0.0)).groupby('mint')[['b', 's']].sum().reindex(alive).fillna(0)
            res[f'{scope}_age{dec}_lat{lat}'] = dict(n=int(len(g)), buy_p50=float(g.b.median()), buy_p90=float(g.b.quantile(.9)), buy_p99=float(g.b.quantile(.99)),
                                                    sell_p50=float(g.s.median()), sell_p90=float(g.s.quantile(.9)))
res['cpu_seconds'] = time.process_time() - t0
json.dump(res, open(sys.argv[2], 'w'), indent=1)
print(json.dumps(res, indent=0)[:3000])
