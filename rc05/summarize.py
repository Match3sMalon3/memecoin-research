import numpy as np, pandas as pd, json
D = pd.read_parquet('rc05_odd.parquet'); rng = np.random.default_rng(5); DELTA = 0.0125; NB = 2000
def cat(lo, hi): return 'meaningful improvement' if lo > DELTA else 'positive but small' if lo > 0 else 'rejected' if hi < DELTA else 'inconclusive'
out = {}
for cfg, g in D.groupby('cfg'):
    g = g.reset_index(drop=True); coin = pd.factorize(g.mint)[0]; nco = coin.max() + 1
    acc = {'P0': np.ones(len(g), bool), 'P1': ~g.M.to_numpy(), 'P2': (g.D < 0.5).to_numpy()}
    net = g.net.to_numpy(); traded = (g.status != 'no_entry').to_numpy()
    def stats(mask, w=None):
        w = np.ones(len(g)) if w is None else w
        per_cand = (net * mask * w).sum() / w.sum()
        tm = mask & traded; per_trade = (net * tm * w).sum() / max((tm * w).sum(), 1e-12)
        return per_cand, per_trade
    res = {}
    boots = []
    for _ in range(NB):
        w = np.bincount(rng.integers(0, nco, nco), minlength=nco)[coin].astype(float)
        boots.append({p: stats(m, w) for p, m in acc.items()} | {
            'H2': (lambda e: ((net * e[0] * traded * w).sum() / max((e[0] * traded * w).sum(), 1e-12)) - ((net * e[1] * traded * w).sum() / max((e[1] * traded * w).sum(), 1e-12)))(
                (g.M.to_numpy() & (g.D < 0.5).to_numpy(), g.M.to_numpy() & (g.D >= 0.5).to_numpy()))})
    for p, m in acc.items():
        pc, pt = stats(m); tm = m & traded
        x = net[tm]
        res[p] = dict(accept_rate=float(m.mean()), net_per_candidate=pc, net_per_trade=pt,
                      net_per_trade_ci=[float(np.percentile([b[p][1] for b in boots], q)) for q in (2.5, 97.5)],
                      net_per_candidate_ci=[float(np.percentile([b[p][0] for b in boots], q)) for q in (2.5, 97.5)],
                      trades=int(tm.sum()), no_entry=int((m & ~traded).sum()), p_loss=float((x < 0).mean()), p10=float(np.percentile(x, 10)),
                      worst1=float(np.percentile(x, 1)), unsold_positions=int(((g.status == 'terminal_unsold').to_numpy() & m).sum()),
                      mean_exit_attempts=float(g.exit_attempts[tm].mean()), mean_entry_attempts=float(g.entry_attempts[m].mean()),
                      capital_utilisation=float((g.dur.to_numpy() * 0.2163 / 600.0 * m).mean()),
                      edge_candidate=bool(np.percentile([b[p][1] for b in boots], 2.5) > 0))
        if p != 'P0':
            d = np.array([b[p][1] - b['P0'][1] for b in boots]); obs = pt - res['P0']['net_per_trade']; lo, hi = np.percentile(d, [2.5, 97.5])
            ra = res[p]['accept_rate']; rnd = []
            for _ in range(1000):                                    # random abstention with the same acceptance share
                keep = rng.random(len(g)) < ra; t2 = keep & traded; rnd.append((net * t2).sum() / max(t2.sum(), 1))
            res[p]['vs_P0_per_trade'] = dict(diff=float(obs), ci=[float(lo), float(hi)], category=cat(lo, hi))
            res[p]['random_abstention_per_trade'] = dict(mean=float(np.mean(rnd)), p95=float(np.percentile(rnd, 95)), p99=float(np.percentile(rnd, 99)),
                                                         policy_beyond_p95=bool(pt > np.percentile(rnd, 95)))
    hm = g.M.to_numpy(); lowD = hm & (g.D < 0.5).to_numpy() & traded; highD = hm & (g.D >= 0.5).to_numpy() & traded
    h2 = net[lowD].mean() - net[highD].mean(); lo, hi = np.percentile([b['H2'] for b in boots], [2.5, 97.5])
    res['H2_within_exposed'] = dict(low_D_trades=int(lowD.sum()), high_D_trades=int(highD.sum()), low_D_net=float(net[lowD].mean()),
                                    high_D_net=float(net[highD].mean()), diff=float(h2), ci=[float(lo), float(hi)], category=cat(lo, hi))
    res['no_trading'] = dict(net_per_candidate=0.0)
    if cfg == 'primary':
        fr = {}
        for name, x in (('H1', None), ('H2', None)):
            pass
        tm1 = acc['P1'] & traded; base = net[traded]
        for q in (0.01, 0.05):
            cut = np.percentile(np.abs(net[traded]), 100 * (1 - q)); keep = np.abs(net) <= cut
            fr[f'H1_top{int(q*100)}pct_absnet_removed'] = float(net[tm1 & keep].mean() - net[traded & keep].mean())
            fr[f'H2_top{int(q*100)}pct_absnet_removed'] = float(net[lowD & keep].mean() - net[highD & keep].mean())
        hrs = g.hour.to_numpy()
        for blk in ((1, 3, 5), (7, 9), (11, 13), (15, 17, 19)):
            k = ~np.isin(hrs, blk)
            fr[f'H1_leave_{blk}'] = float(net[tm1 & k].mean() - net[traded & k].mean()); fr[f'H2_leave_{blk}'] = float(net[lowD & k].mean() - net[highD & k].mean())
        res['fragility'] = fr
    out[cfg] = res
json.dump(out, open('rc05_summary.json', 'w'), indent=1)
for cfg, r in out.items():
    print(f'== {cfg}')
    for p in ('P0', 'P1', 'P2'):
        x = r[p]; s = f"  {p}: accept {x['accept_rate']:.3f} | per cand {x['net_per_candidate']:+.4f} | per trade {x['net_per_trade']:+.4f} {[round(v,4) for v in x['net_per_trade_ci']]} | P(loss) {x['p_loss']:.2f} | unsold {x['unsold_positions']} | edge {x['edge_candidate']}"
        if p != 'P0': s += f" | vs P0 {x['vs_P0_per_trade']['diff']:+.4f} {[round(v,4) for v in x['vs_P0_per_trade']['ci']]} {x['vs_P0_per_trade']['category']} | beyond random p95 {x['random_abstention_per_trade']['policy_beyond_p95']}"
        print(s)
    h = r['H2_within_exposed']; print(f"  H2 within exposed: lowD {h['low_D_net']:+.4f} (n={h['low_D_trades']}) highD {h['high_D_net']:+.4f} (n={h['high_D_trades']}) diff {h['diff']:+.4f} {[round(v,4) for v in h['ci']]} {h['category']}")
    if 'fragility' in r: print('  fragility', {k: round(v, 4) for k, v in r['fragility'].items()})
