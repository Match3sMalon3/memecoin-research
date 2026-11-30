"""RC05 follow-up (no change to RC05 results): decompose net per trade into gross market return, protocol fees,
price impact, transaction attempt costs and failed-liquidation losses. Same candidates, seeds and engine config as
RC05 primary (odd hours); asserts the recomputed nets equal rc05_odd.parquet."""
import numpy as np, pandas as pd, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.argv = [sys.argv[0], 'odd']
src = open(os.path.join(HERE, 'run.py')).read().split("if MODE == 'even':")[0]
exec(compile(src, 'run.py', 'exec'))
import engine as en
ref = pd.read_parquet(os.path.join(HERE, 'rc05_odd.parquet')); ref = ref[ref.cfg == 'primary'].reset_index(drop=True)
rows = []
for n, c in enumerate(C.itertuples()):
    cn = coin(c.ci); o = en.run_position(cn, c.k, 9000 + n, CFGS['primary'], None)['X2']
    assert abs(o['net'] - ref.net[n]) < 1e-9, n
    r = dict(M=c.M, status=o['status'], net=o['net'], attempts=-(o.get('entry_cost', 0) + o.get('exit_cost', 0)))
    if o['status'] == 'curve':
        t = cn.t; T = o['T']; ie, ix = o['entry_idx'], o['exit_idx']
        pe = t['R1'][ie] / t['R2'][ie]; px = t['R1'][ix] / t['R2'][ix]; quote = (t['R1'][ix] + en.S) * T / t['R2'][ix]
        r.update(gross_market=T * (px - pe), entry_fee=-(en.STAKE - en.S), entry_impact=T * pe - en.S,
                 exit_impact=quote - T * px, exit_fee=-quote * en.FEE)
        assert abs(sum(r[k] for k in ('gross_market', 'entry_fee', 'entry_impact', 'exit_impact', 'exit_fee', 'attempts')) - o['net']) < 1e-9
    rows.append(r)
D = pd.DataFrame(rows); out = {}
for name, m in (('P0', np.ones(len(D), bool)), ('P1', ~D.M.to_numpy())):
    d = D[m & (D.status != 'no_entry')]; n = len(d); cv = d[d.status == 'curve']
    comp = {k: float(cv[k].sum() / n) for k in ('gross_market', 'entry_fee', 'exit_fee', 'entry_impact', 'exit_impact')}
    comp['attempt_costs'] = float(d.attempts.sum() / n)
    comp['pool_exits_net'] = float(d[d.status == 'pool'].net.sum() / n) - float(d[d.status == 'pool'].attempts.sum() / n)
    comp['failed_liquidation_losses'] = float(d[d.status == 'terminal_unsold'].net.sum() / n) - float(d[d.status == 'terminal_unsold'].attempts.sum() / n)
    comp['total_net_per_trade'] = float(d.net.sum() / n)
    comp['check_sum'] = float(sum(v for k, v in comp.items() if k not in ('total_net_per_trade',)))
    comp['n_trades'] = n; comp['curve_exits'] = len(cv)
    comp['gross_market_per_curve_trade_ci'] = [float(x) for x in np.percentile([cv.gross_market.sample(len(cv), replace=True, random_state=s).mean() for s in range(1000)], [2.5, 97.5])]
    out[name] = comp
    print(name, {k: (round(v, 5) if isinstance(v, float) else v) for k, v in comp.items()})
pd.Series(out).to_json(os.path.join(HERE, 'decomposition.json'), indent=1)
