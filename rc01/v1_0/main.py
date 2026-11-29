import numpy as np, pickle, json, itertools, sys
from rc01 import *
toks, excl = pickle.load(open('toks_rc01.pkl', 'rb'))
OUT = {}
def stats(d, hours):
    """mean, and 95% CI by resampling launch hours (cluster bootstrap)"""
    d = np.asarray(d); hours = np.asarray(hours); hs = np.unique(hours); rng = np.random.default_rng(7)
    bs = []
    for _ in range(2000):
        pick = rng.choice(hs, len(hs)); bs.append(np.concatenate([d[hours == h] for h in pick]).mean())
    return dict(n=len(d), mean=float(d.mean()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)))

def endpoint(rows, i2, i3):
    h = [r['hour'] for r in rows]
    n1 = np.array([r['n1'] for r in rows]); n2 = np.array([r['n2'][i2] for r in rows]); n3 = np.array([r['n3'][i3] for r in rows])
    return dict(X1_net=stats(n1, h), X2_net=stats(n2, h), X3_net=stats(n3, h), X2_minus_X1=stats(n2 - n1, h), X3_minus_X1=stats(n3 - n1, h)), n1, n2, n3

for lat in (1, 4):
    rows = run(toks, lat)
    i2, i3, d2e, d3e, ev, od = select(rows)
    frozen = dict(lat=lat, X2=dict(SL=SLS[i2[0]], TP=TPS[i2[1]], TS=TSS[i2[2]]), X3=dict(zip(('D_blocks', 'dmin', 'theta'), ABS[i3])))
    json.dump(frozen, open(f'frozen_lat{lat}.json', 'w'))              # frozen before odd-hour outcomes are computed
    search = dict(X2_even_mean_diff={f'{SLS[a]}/{TPS[b]}/{TSS[c]}': float(d2e[a, b, c]) for a, b, c in itertools.product(range(5), range(5), range(5))},
                  X3_even_mean_diff={str(c): float(v) for c, v in zip(ABS, d3e)})
    json.dump(search, open(f'search_record_lat{lat}.json', 'w'), indent=0)
    res, n1, n2, n3 = endpoint(od, i2, i3)
    res_all, *_ = endpoint(rows, i2, i3)
    strat = {lab: endpoint([r for r in od if r['mayhem'] == m], i2, i3)[0] for lab, m in (('mayhem', True), ('normal', False))}
    # fragility on odd-hour paired differences
    frag = {}
    for name, d in (('X2-X1', n2 - n1), ('X3-X1', n3 - n1)):
        o = np.sort(d)[::-1]; f = {}
        f['top3_removed'] = float(o[3:].mean())
        f['top1pct_removed'] = float(o[int(np.ceil(0.01 * len(o))):].mean()); f['top5pct_removed'] = float(o[int(np.ceil(0.05 * len(o))):].mean())
        hrs = np.array([r['hour'] for r in od]); blocks = [range(0, 5), range(5, 10), range(10, 15), range(15, 21)]
        f['leave_block_out'] = [float(d[~np.isin(hrs, list(b))].mean()) for b in blocks]
        frag[name] = f
    # random-entry baseline, same frozen exits, odd hours
    rnd = run(toks, lat, rng=np.random.default_rng(11))
    rod = [r for r in rnd if r['hour'] % 2 == 1]
    rres, *_ = endpoint(rod, i2, i3)
    OUT[lat] = dict(frozen=frozen, n_entries=len(rows), n_even=len(ev), n_odd=len(od), odd=res, all_hours=res_all, strata_odd=strat,
                    fragility_odd=frag, random_entry_odd=rres, graduated_entries=int(sum(r['grad'] for r in rows)))
    print(json.dumps({lat: OUT[lat]}, indent=1)[:6000], flush=True)
json.dump(OUT, open('rc01_dev_results.json', 'w'), indent=1)
