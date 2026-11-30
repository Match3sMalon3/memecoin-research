"""RC06-A analysis (spec v1 + A1). Period-1 classification uses period-1 data only; outcomes are period 2."""
import numpy as np, pandas as pd, duckdb, json
rng = np.random.default_rng(20261130); NB = 2000; FEE = 0.0125
P = pd.read_parquet('positions.parquet')
rem = np.maximum(P.tok_bought - P.tok_sold, 0.0)
curve_val = np.minimum(P.R1 * rem / (P.R2 + rem), P.R3).fillna(0.0) * (1 - FEE)
pool_val = (P.PQ * rem / (P.PC + rem)).fillna(0.0) * (1 - FEE)
P['inv_value'] = np.where(P.PC.notna(), pool_val, curve_val)
P['net'] = P.sell_recv - P.buy_paid - P.landed_txc - P.failed_txc + P.inv_value
P['is_pos'] = P.buy_paid > 0
P['incomplete'] = (P.tok_sold > 1.01 * P.tok_bought)
P['speedy'] = P.is_pos & ((P.first_buy_age < 2) | P.bought_in_launch_block.fillna(False))
creators = set(pd.read_parquet('creator_wallets.parquet').wallet)
# wallet-period aggregates (creator positions excluded; incomplete positions excluded; failed-only pairs keep their costs)
use = ~P.is_creator_position & ~P.incomplete
W = P[use].groupby(['wallet', 'period']).agg(positions=('is_pos', 'sum'), volume=('buy_paid', 'sum'), net=('net', 'sum'),
        best=('net', 'max'), protocol_fees=('protocol_fees', 'sum'), landed_txc=('landed_txc', 'sum'), failed_txc=('failed_txc', 'sum'),
        inv_value=('inv_value', 'sum'), failed_attempts=('failed_attempts', 'sum')).unstack('period')
inc = P[P.is_pos | P.incomplete].groupby(['wallet', 'period']).incomplete.mean().unstack('period').fillna(0)
spd = P[P.is_pos].groupby('wallet').speedy.mean()
W.columns = [f'{a}_{b}' for a, b in W.columns]; W = W.fillna(0)
W['inc_share'] = inc.max(axis=1).reindex(W.index).fillna(0); W['speed'] = spd.reindex(W.index).fillna(0) >= 0.5
W['creator'] = W.index.isin(creators)
elig = (W.positions_1 >= 20) & (W.volume_1 >= 1) & (W.positions_2 >= 10) & (W.volume_2 >= 1) & (W.inc_share <= 0.2)
E = W[elig].copy()
E['rov1'] = E.net_1 / E.volume_1; E['rov2'] = E.net_2 / E.volume_2; E['rov1_xbest'] = (E.net_1 - E.best_1) / E.volume_1
q20, q80 = E.rov1.quantile([0.2, 0.8])
E['group'] = np.where((E.rov1 >= q80) & (E.rov1_xbest > 0), 'winner', np.where(E.rov1 <= q20, 'loser', np.where((E.rov1 > q20) & (E.rov1 < q80), 'ordinary', 'top_quintile_lucky')))
# coordinated wallets: co-buy linkage of eligible wallets (first curve buy within 10 slots, >=5 coins, >=50% of the smaller wallet's coins)
c = duckdb.connect(); c.execute("PRAGMA disable_progress_bar; PRAGMA memory_limit='5GB'")
c.register('ew', pd.DataFrame({'wallet': E.index}))
pairs = c.sql("""with fb as (select * from 'first_buys.parquet'), l as (select fb.* from fb join ew using (wallet)),
   p as (select l.wallet a, f.wallet b, count(distinct l.mint) n from l join fb f on f.mint = l.mint and f.wallet <> l.wallet
         and abs(f.first_buy_slot - l.first_buy_slot) <= 10 group by 1, 2 having count(distinct l.mint) >= 5),
   nc as (select wallet, count(*) coins from fb group by 1)
   select p.a, p.b, p.n, least(na.coins, nb.coins) mc from p join nc na on na.wallet = p.a join nc nb on nb.wallet = p.b""").df()
pairs = pairs[pairs.n >= 0.5 * pairs.mc]
parent = {}
def find(x):
    while parent.get(x, x) != x: parent[x] = parent.get(parent[x], parent[x]); x = parent[x]
    return x
for a, b in zip(pairs.a, pairs.b): ra, rb = find(a), find(b); parent[ra] = rb if ra != rb else rb
E['cluster'] = [find(w) if (w in parent or w in set(pairs.b)) else None for w in E.index]
in_cluster = set(pairs.a) | set(pairs.b)
E['coordinated'] = E.index.isin(in_cluster)
E['clean'] = ~E.coordinated & ~E.speed & ~E.creator
def agg_rov(df, w=None):
    w = np.ones(len(df)) if w is None else w
    return float((df.net_2 * w).sum() / (df.volume_2 * w).sum())
def boot(fn, *dfs):
    out = []
    for _ in range(NB):
        out.append(fn(*[d.iloc[rng.integers(0, len(d), len(d))] for d in dfs]))
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]
res = dict(eligible=int(len(E)), groups=E.group.value_counts().to_dict(), clean=int(E.clean.sum()),
           coordinated=int(E.coordinated.sum()), speed=int(E.speed.sum()), creator=int(E.creator.sum()),
           quintile_cuts=[float(q20), float(q80)])
def describe(df):
    return dict(wallets=int(len(df)), positions_2=int(df.positions_2.sum()), volume_2=float(df.volume_2.sum()), net_2=float(df.net_2.sum()),
                agg_rov2=agg_rov(df) if len(df) else None, mean_rov2=float(df.rov2.mean()) if len(df) else None,
                share_profitable_2=float((df.net_2 > 0).mean()) if len(df) else None,
                costs_2=dict(protocol_fees=float(df.protocol_fees_2.sum()), network_fees_tips=float(df.landed_txc_2.sum()),
                             failed_attempt_costs=float(df.failed_txc_2.sum()), end_of_day_inventory=float(df.inv_value_2.sum())))
for scope, base in (('clean', E[E.clean]), ('all_eligible', E)):
    r = {g: describe(base[base.group == g]) for g in ('winner', 'ordinary', 'loser', 'top_quintile_lucky')}
    wn, od, ls = base[base.group == 'winner'], base[base.group == 'ordinary'], base[base.group == 'loser']
    if len(wn) > 1:
        r['winner_agg_rov2_ci'] = boot(agg_rov, wn)
        r['winner_minus_ordinary_mean_rov2'] = float(wn.rov2.mean() - od.rov2.mean())
        r['winner_minus_ordinary_ci'] = boot(lambda a, b: a.rov2.mean() - b.rov2.mean(), wn, od)
        r['loser_minus_ordinary_mean_rov2'] = float(ls.rov2.mean() - od.rov2.mean()); r['loser_minus_ordinary_ci'] = boot(lambda a, b: a.rov2.mean() - b.rov2.mean(), ls, od)
    from scipy.stats import spearmanr
    rho = spearmanr(base.rov1, base.rov2).correlation
    null = [spearmanr(base.rov1, rng.permutation(base.rov2.to_numpy())).correlation for _ in range(500)]
    r['spearman_rov1_rov2'] = float(rho); r['spearman_null_p95'] = float(np.percentile(null, 95))
    res[scope] = r
gate = res['clean'].get('winner_agg_rov2_ci', [0])[0] > 0 and res['clean'].get('winner_minus_ordinary_ci', [0])[0] > 0
res['gate'] = dict(a_winner_agg_rov2_lo=res['clean'].get('winner_agg_rov2_ci', [None])[0], b_winner_minus_ordinary_lo=res['clean'].get('winner_minus_ordinary_ci', [None])[0], passed=bool(gate))
json.dump(res, open('rc06a_results.json', 'w'), indent=1, default=float)
E.to_parquet('rc06a_wallets.parquet')
print(json.dumps({k: v for k, v in res.items() if k not in ('clean', 'all_eligible')}, default=float))
for scope in ('clean', 'all_eligible'):
    r = res[scope]; print('==', scope, 'spearman', round(r['spearman_rov1_rov2'], 3), 'null p95', round(r['spearman_null_p95'], 3))
    for g in ('winner', 'ordinary', 'loser', 'top_quintile_lucky'):
        d = r[g]; print(f"  {g:20} n={d['wallets']:5} agg ROV2 {d['agg_rov2'] if d['agg_rov2'] is None else round(d['agg_rov2'],4)} mean ROV2 {d['mean_rov2'] if d['mean_rov2'] is None else round(d['mean_rov2'],4)} profitable {d['share_profitable_2'] if d['share_profitable_2'] is None else round(d['share_profitable_2'],3)} net2 {round(d['net_2'],1)} vol2 {round(d['volume_2'],0)}")
    if 'winner_agg_rov2_ci' in r:
        print('  winner agg ROV2 CI', [round(x, 4) for x in r['winner_agg_rov2_ci']], '| winner-ordinary', round(r['winner_minus_ordinary_mean_rov2'], 4), [round(x, 4) for x in r['winner_minus_ordinary_ci']],
              '| loser-ordinary', round(r['loser_minus_ordinary_mean_rov2'], 4), [round(x, 4) for x in r['loser_minus_ordinary_ci']])
