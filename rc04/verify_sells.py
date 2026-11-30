"""RC04-A requirement 5 (continued): participant sell quotes and the real-SOL limit, on canonical events of the
same extreme coins and on a random sample of agent-rise events."""
import numpy as np, pandas as pd, json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recorder'))
from backfill_blocks import read_block
AG = 'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'
ev = pd.read_parquet('../rc03/ev.parquet'); ar = ev[(ev.kind == 'agent_rise') & (ev.status == 'ok')]
pick = pd.concat([ar.sort_values('R').drop_duplicates('mint').head(4), ar.sample(8, random_state=3)])
out = []
for r in pick.itertuples():
    rows = []
    for s in range(r.b - 10, r.b + 40):
        st, bt, x = read_block(int(s), set()); rows += [y for y in x if y[3] == r.mint]
    c = pd.DataFrame(rows, columns=['recv', 'slot', 'sig', 'mint', 'is_buy', 'sol', 'tok', 'user', 'bts', 'vsol', 'vtok', 'rsol', 'pf', 'cf',
                                    'creator', 'src', 'btime', 'pos', 'g', 'k', 'ord', 'live']).sort_values(['slot', 'pos', 'ord'])
    c = c.assign(pv=c.vsol.shift(), pt=c.vtok.shift()).iloc[1:]
    ps = c[(c.user != AG) & (~c.is_buy)]
    qs = ps.pv * ps.tok / (ps.pt + ps.tok)                     # SOL out (before fee) from the prior state
    # value of a 0.5 SOL position bought at the window start, sold at each canonical state, vs real SOL in the curve
    first = c.iloc[0]; s_ = 0.5 * (1 - 0.0125); T = first.pt * s_ / (first.pv + s_) if not np.isnan(first.pv) else first.vtok * s_ / (first.vsol + s_)
    val = c.vsol * T / (c.vtok + T)
    out.append(dict(mint=r.mint, events=len(c), participant_sells=len(ps),
                    sell_quote_median_rel_err=float(np.median(np.abs(qs - ps.sol) / ps.sol)) if len(ps) else None,
                    max_position_value_sol=float(val.max()), min_real_sol=float(c.rsol.min()),
                    states_where_value_exceeds_real_sol=int((val > c.rsol).sum()), vsol_minus_rsol_range=[float((c.vsol - c.rsol).min()), float((c.vsol - c.rsol).max())]))
    print(json.dumps(out[-1]), flush=True)
json.dump(out, open('verify_sells.json', 'w'), indent=1)
