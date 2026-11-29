"""RC01 v1.1 development run. Pre-declared before running:
- Delays 1 and 4 blocks: re-run the even-hour selection under v1.1 (implementation fix), write frozen_v1.1_lat*.json
  BEFORE odd-hour statistics are computed, and report whether the selection differs from v1.0's frozen values.
- Measured-latency scenarios (sensitivity only, no selection): 10, 33 and 51 blocks = measured receipt delay
  p50 1.8 s (Claude workspace), p90 6.7 s (workspace), p50 10.5 s (Don's Mac), each at 0.2163 s/block, plus an
  ASSUMED 2 blocks to send and land (execution latency is not measured). They use the 4-block parameters.
- Graduated executions valued at last curve state (A3) in the primary; excluded in a sensitivity.
"""
import numpy as np, pickle, json, itertools
import rc01
from rc01 import *

toks, excl = pickle.load(open('toks_rc01.pkl', 'rb'))
rc01.DATA_END_SLOT = int(max(t['slot'][-1] for t in toks))
V10 = {1: json.load(open('results_v1.0/frozen_lat1.json')), 4: json.load(open('results_v1.0/frozen_lat4.json'))}

def stats(d, hours):
    d = np.asarray(d); hours = np.asarray(hours); hs = np.unique(hours); rng = np.random.default_rng(7); bs = []
    for _ in range(2000):
        pick = rng.choice(hs, len(hs)); bs.append(np.concatenate([d[hours == h] for h in pick]).mean())
    return dict(n=len(d), mean=float(d.mean()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)))

def endpoint(rows, i2, i3, exclude_graduated=False):
    rows = usable(rows, i2, i3, exclude_graduated); h = [r['hour'] for r in rows]
    n1 = np.array([r['n1'] for r in rows]); n2 = np.array([r['n2'][i2] for r in rows]); n3 = np.array([r['n3'][i3] for r in rows])
    return dict(X1_net=stats(n1, h), X2_net=stats(n2, h), X3_net=stats(n3, h),
                X2_minus_X1=stats(n2 - n1, h), X3_minus_X1=stats(n3 - n1, h)), n1, n2, n3, rows

def frag(d, rows):
    o = np.sort(d)[::-1]; hrs = np.array([r['hour'] for r in rows])
    blocks_ = [range(0, 5), range(5, 10), range(10, 15), range(15, 21)]
    return dict(top3_removed=float(o[3:].mean()), top1pct_removed=float(o[int(np.ceil(.01 * len(o))):].mean()),
                top5pct_removed=float(o[int(np.ceil(.05 * len(o))):].mean()),
                leave_block_out=[float(d[~np.isin(hrs, list(b))].mean()) for b in blocks_])

def params(i2, i3):
    return dict(X2=dict(SL=SLS[i2[0]], TP=TPS[i2[1]], TS=TSS[i2[2]]), X3=dict(zip(('D_blocks', 'dmin', 'theta'), ABS[i3])))

OUT = {}; sel = {}
for lat in (1, 4, 10, 33, 51):
    rows = run(toks, lat)
    if lat in (1, 4):
        i2, i3, d2e, d3e, ev, od = select(rows)
        fz = dict(lat=lat, **params(i2, i3)); sel[lat] = (i2, i3)
        json.dump(fz, open(f'results_v1.1/frozen_v1.1_lat{lat}.json', 'w'))
        json.dump(dict(X2_even_mean_diff={f'{SLS[a]}/{TPS[b]}/{TSS[c]}': float(d2e[a, b, c]) for a, b, c in itertools.product(range(5), range(5), range(5))},
                       X3_even_mean_diff={str(c): float(v) for c, v in zip(ABS, d3e)}), open(f'results_v1.1/search_record_v1.1_lat{lat}.json', 'w'), indent=0)
        changed = {k: (V10[lat][k], fz[k]) for k in ('X2', 'X3') if V10[lat][k] != fz[k]}
    else:
        i2, i3 = sel[4]; od = [r for r in rows if r['hour'] % 2 == 1]; fz = dict(lat=lat, uses='lat4 parameters', **params(i2, i3)); changed = None
    res, n1, n2, n3, odu = endpoint(od, i2, i3)
    res_ng, *_ = endpoint(od, i2, i3, exclude_graduated=True)
    strat = {lab: endpoint([r for r in od if r['mayhem'] == m], i2, i3)[0] for lab, m in (('mayhem', True), ('normal', False))}
    rnd = run(toks, lat, rng=np.random.default_rng(11)); rres = endpoint([r for r in rnd if r['hour'] % 2 == 1], i2, i3)[0]
    OUT[lat] = dict(params=fz, selection_changed_vs_v1_0=changed, n_entries=len(rows), n_odd_usable=len(odu),
                    odd=res, odd_excluding_graduated=res_ng, strata_odd=strat,
                    fragility_odd={'X2-X1': frag(n2 - n1, odu), 'X3-X1': frag(n3 - n1, odu)}, random_entry_odd=rres,
                    status_counts_odd={'X1': {s: sum(r['s1'] == s for r in od) for s in ('ok', 'graduated', 'window')}})
    print(lat, json.dumps({k: OUT[lat][k] for k in ('params', 'selection_changed_vs_v1_0', 'n_entries', 'n_odd_usable')}), flush=True)
json.dump(OUT, open('results_v1.1/rc01_dev_results_v1.1.json', 'w'), indent=1)
