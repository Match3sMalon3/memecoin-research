"""Issue #2 item 4: corrected descriptive audit of the 15 Oct trade paths (development data, pre-HOLDOUT-1).
Aggregate, read-only, no wallet column used. Replaces nothing; gt/queue_capital_check.py is preserved.
Usage: python3 -I gt/queue_audit.py <paths_r3.parquet> <out.json>"""
import sys, json, time
import numpy as np, pandas as pd

t0 = time.process_time()
cols = ['mint', 'ts', 'slot', 'idx', 'is_buy', 'sol', 'R1', 'R2', 'R3', 'age', 'launch_ts', 'fee_lamports']
d = pd.read_parquet(sys.argv[1], columns=cols)
A = {'rows': len(d), 'mints': int(d.mint.nunique())}

# --- field semantics ---
A['age_equals_ts_minus_launch_ts'] = bool((d.age == d.ts - d.launch_ts).all())
A['first_trade_age_gt0_mints'] = int((d.groupby('mint').age.min() > 0).sum())
d['k'] = d.R1 * d.R2
km = d.groupby('mint').k.agg(['median', 'min', 'max'])
classic = np.isclose(km['median'], 30 * 1.073e9, rtol=1e-6) & ((km['max'] - km['min']) / km['median'] < 1e-6)
A['classic_constant_k_mints'] = int(classic.sum())
A['nonclassic_or_variable_k_mints'] = int((~classic).sum())
d = d[d.mint.isin(set(km.index[classic]))].sort_values(['mint', 'slot', 'idx']).reset_index(drop=True)
prev = d.groupby('mint').R1.shift()
before = np.where(d.is_buy, d.R1 - d.sol, d.R1 + d.sol)
cont = np.isclose(before, prev, atol=1e-7) | prev.isna()
A['classic_rows'] = len(d)
A['classic_reserve_continuity_frac'] = float(cont.mean())
A['classic_continuity_breaks'] = int((~cont).sum())
dR = (d.R1 - prev)[prev.notna() & cont]
A['sol_equals_abs_dR1_where_continuous'] = float(np.isclose(dR.abs(), d.sol[prev.notna() & cont], atol=1e-7).mean())
A['R3_equals_R1_minus_30_classic'] = float(np.isclose(d.R3, d.R1 - 30, atol=1e-6).mean())
A['network_fee_over_sol_quantiles'] = {str(q): float(v) for q, v in (d.fee_lamports / (d.sol * 1e9)).dropna().quantile([.1, .5, .9]).items()}
A['semantics_note'] = ('sol = change of the virtual SOL reserve (net of the 1.25% protocol fee); fee_lamports is the network fee '
                       '(median 0.04% of sol), not the protocol fee; age = ts - launch_ts in whole seconds; within-second order unknown '
                       'beyond (slot, idx); classic filter = constant k = 30 x 1.073e9 within mint; non-classic mints (e.g. other curve '
                       'configurations) excluded; continuity breaks indicate missing rows or ordering issues (D23).')
d['brk'] = ~cont

# --- windows ---
rows = {}
last_by = lambda sub: sub.groupby('mint').R1.last()
for a in (0, 10, 60, 300):
    upto_a = d[d.age <= a]
    alive = upto_a.mint.unique()
    R_a = last_by(upto_a)
    for L in (1, 2, 5):
        upto = d[(d.age <= a + L) & d.mint.isin(alive)]
        R_aL = last_by(upto).reindex(alive)
        net = (R_aL - R_a.reindex(alive))
        w = d[(d.age > a) & (d.age <= a + L) & d.mint.isin(alive)]
        gb = w[w.is_buy].groupby('mint').sol.sum().reindex(alive).fillna(0)
        gs = w[~w.is_buy].groupby('mint').sol.sum().reindex(alive).fillna(0)
        brk = w.groupby('mint').brk.any().reindex(alive).fillna(False)
        for scope in ('all', 'active_prior'):
            if scope == 'active_prior':
                if a == 0:
                    continue          # no strictly-prior window at age 0
                pre = d[(d.age >= a - 10) & (d.age < a) & d.is_buy].groupby('mint').sol.sum()
                sel = pd.Index(alive).intersection(pre[pre >= 1].index)
            else:
                sel = pd.Index(alive)
            n, nb, gb_, gs_ = net.reindex(sel), brk.reindex(sel), gb.reindex(sel), gs.reindex(sel)
            q = lambda s: {p: float(s.quantile(p)) for p in (.1, .5, .9, .99)}
            rows[f'{scope}|age{a}|lat{L}'] = dict(denominator_mints=int(len(sel)), any_trade_frac=float(((gb_ + gs_) > 0).mean()),
                                                  window_with_continuity_break_frac=float(nb.mean()),
                                                  net_reserve_change=q(n), gross_buy=q(gb_), gross_sell=q(gs_))
A['windows'] = rows
A['interpretation_limits'] = ('Descriptive one-day statistics of observed flows inside hypothetical latency windows. Not an actual queue '
                              'position (that needs the participant\'s own landed transaction) and not GT-05 X, which is a modelled net '
                              'shift ahead of the participant. Gross quantiles must not be compared directly to X.')
A['cpu_seconds'] = time.process_time() - t0
json.dump(A, open(sys.argv[2], 'w'), indent=1)
print(json.dumps({k: v for k, v in A.items() if k != 'windows'}, indent=1))
for k, v in rows.items():
    print(k, v['denominator_mints'], round(v['any_trade_frac'], 3), round(v['window_with_continuity_break_frac'], 3),
          'net', {p: round(x, 3) for p, x in v['net_reserve_change'].items()}, 'sell', {p: round(x, 3) for p, x in v['gross_sell'].items()})
