"""RC04-A requirement 5: adversarial check of RC03's most extreme agent-rise paths against canonical blocks.
Checks per traded slot: (a) reserves vs dataset R1/R2, (b) order, (c) Mayhem mechanics, (d) participant quote."""
import numpy as np, pandas as pd, json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recorder'))
from backfill_blocks import read_block
AG = 'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'; FEE_IN = 0.0125
ev = pd.read_parquet(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rc03', 'ev.parquet'))
ex = ev[(ev.kind == 'agent_rise') & (ev.status == 'ok')].sort_values('R').drop_duplicates('mint').head(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
P = os.environ.get('PATHS_PARQUET', '../data/derived/oct15/paths.parquet')
report = []
for r in ex.itertuples():
    d = pd.read_parquet(P, filters=[('mint', '=', r.mint)]).sort_values(['slot', 'idx'], kind='stable').reset_index(drop=True)
    win = d[(d.slot > r.b - 12) & (d.slot <= r.b + 120)]
    slots = sorted(win.slot.unique())[:30]
    canon = []
    for s in slots:
        st, bt, rows = read_block(int(s), set())
        canon += [x for x in rows if x[3] == r.mint]
    c = pd.DataFrame(canon, columns=['recv', 'slot', 'sig', 'mint', 'is_buy', 'sol', 'tok', 'user', 'bts', 'vsol', 'vtok', 'rsol', 'pf', 'cf',
                                      'creator', 'src', 'btime', 'pos', 'g', 'k', 'ord', 'live']).sort_values(['slot', 'pos', 'ord'])
    dd = d[d.slot.isin(slots)].reset_index(drop=True)
    n = min(len(c), len(dd)); a = c.iloc[:n].reset_index(drop=True); b = dd.iloc[:n]
    same_order = bool((a.user.values == b.w.values).all() and (a.is_buy.values == b.is_buy.values).all())
    r1_err = float(np.max(np.abs(a.vsol.values - b.R1.values) / b.R1.values)); r2_err = float(np.max(np.abs(a.vtok.values - b.R2.values) / b.R2.values))
    # mechanics and quotes on the canonical chain (pre-state = previous event's post-state in canonical order)
    a = a.assign(pre_v=a.vsol.shift(), pre_t=a.vtok.shift()).iloc[1:]
    ag = a.user == AG; dv = (a.vsol - a.pre_v).abs()
    ratio_agent = (dv[ag] / a.sol[ag]).median() if ag.any() else np.nan
    pa = a[~ag & a.is_buy]
    q = pa.pre_t * (pa.sol) / (pa.pre_v + pa.sol)            # tokens out for sol into the curve (sol is net of fee in the event)
    qerr = float(np.median(np.abs(q - pa.tok) / pa.tok)) if len(pa) else np.nan
    report.append(dict(mint=r.mint, R_rc03=float(r.R), slots_checked=len(slots), canonical_events=len(c), dataset_events=len(dd),
                       counts_equal=len(c) == len(dd), same_order_and_side=same_order, max_rel_err_R1=r1_err, max_rel_err_R2=r2_err,
                       agent_trades=int(ag.sum()), agent_vsol_move_per_sol_median=float(ratio_agent),
                       participant_buys=int(len(pa)), participant_quote_median_rel_err=qerr,
                       vsol_min=float(a.vsol.min()), vsol_max=float(a.vsol.max())))
    print(json.dumps(report[-1]), flush=True)
json.dump(report, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'verify_extremes.json'), 'w'), indent=1)
