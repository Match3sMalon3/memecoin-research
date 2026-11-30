import numpy as np, pandas as pd, json
D = pd.read_parquet('accessibility_rows.parquet'); rng = np.random.default_rng(7); STAKE = 0.5
scen = [c[:-3] for c in D.columns if c.endswith('_st')]
coin = pd.factorize(D.mint)[0]; nco = coin.max() + 1
def boot_mean(x):
    bs = []
    for _ in range(1000):
        m = np.bincount(rng.integers(0, nco, nco), minlength=nco)[coin]; bs.append((x * m).sum() / m.sum())
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
out = {}
for sname in scen:
    st = D[f'{sname}_st']; keep = (st != 'censored').to_numpy(); d = D[keep]; grad = (d[f'{sname}_st'] == 'graduated').to_numpy()
    res = dict(n=int(keep.sum()), censored=int((~keep).sum()), graduated_at_exec=int(grad.sum()),
               reversed_at_info=float(d[f'{sname}_info_rev'].mean()))
    for liq in ('c', 'f'):
        for d15 in ('mark', 'zero'):
            v = d[f'{sname}_{liq}'].to_numpy().copy(); hold = d[f'hold_{liq}'].to_numpy().copy()
            if d15 == 'zero': v[grad] = 0.0; hold[d.hold_grad.to_numpy()] = 0.0
            pre = d[f'pre_{liq}'].to_numpy()
            A = (v - hold) / STAKE; G = (v - pre) / STAKE
            # bootstrap over coins on the kept rows
            c_ = pd.factorize(d.mint)[0]; nc_ = c_.max() + 1; bs = []
            for _ in range(1000):
                m = np.bincount(rng.integers(0, nc_, nc_), minlength=nc_)[c_]; bs.append((A * m).sum() / m.sum())
            per_coin = pd.Series(A).groupby(c_).mean()
            res[f'{liq}|{d15}'] = dict(A_mean=float(A.mean()), A_ci95=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                                       A_median=float(np.median(A)), A_p10=float(np.percentile(A, 10)), A_p90=float(np.percentile(A, 90)),
                                       G_mean=float(G.mean()), G_median=float(np.median(G)), reversed_at_exec=float((v <= pre).mean()),
                                       coins_with_mean_A_pos=float((per_coin > 0).mean()), per_coin_A_q10_50_90=[float(q) for q in per_coin.quantile([.1, .5, .9])],
                                       A_mean_even=float(A[d.hour.to_numpy() % 2 == 0].mean()), A_mean_odd=float(A[d.hour.to_numpy() % 2 == 1].mean()))
    out[sname] = res
json.dump(out, open('accessibility_summary.json', 'w'), indent=1)
peak = D.peak_c.to_numpy(); pre = D.pre_c.to_numpy()
print('peak gain over pre (capped): median', round(float(np.median((peak - pre) / STAKE)), 3), '| peak quote unpayable share', round(float((D.peak_f == 0).mean()), 3))
print(f"{'scenario':16} {'rev@info':>8} {'rev@exec':>8} {'A mean c|mark':>14} {'CI':>18} {'A mean f|zero':>14} {'CI':>18} {'coins A>0':>9}")
for s_, r in out.items():
    a = r['c|mark']; b = r['f|zero']
    print(f"{s_:16} {r['reversed_at_info']:8.3f} {a['reversed_at_exec']:8.3f} {a['A_mean']:14.4f} {str([round(x,4) for x in a['A_ci95']]):>18} {b['A_mean']:14.4f} {str([round(x,4) for x in b['A_ci95']]):>18} {a['coins_with_mean_A_pos']:9.3f}")
dc = np.load('decay_curve_median.npy'); print('median gain over pre by blocks after b:', {k: round(float(dc[k]), 3) for k in (0, 1, 2, 3, 5, 8, 10, 25, 60, 150)})
