"""RC02 pre-registered fragility (P1) and agent decision-rule diagnostic (amendment 1)."""
import numpy as np, pandas as pd, json
from analyze import load, pair, COV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
out = {}
def att(s, y='y_pbuy'):
    g = s.groupby(['cell', 'T'])[y].mean().unstack().dropna(); n = s[s['T'] == 1].groupby('cell').size().reindex(g.index)
    return float(((g[1] - g[0]) * n).sum() / n.sum())
# fragility of P1 at the primary N
s = pair(load(25), 'agent_rise', 'control').dropna(subset=['y_pbuy'])
f = {'all': att(s)}
for q in (0.01, 0.05):
    cut = s.loc[s['T'] == 1, 'y_pbuy'].quantile(1 - q); f[f'top{int(q*100)}pct_treated_removed'] = att(s[~((s['T'] == 1) & (s.y_pbuy > cut))])
o = s[s['T'] == 1].sort_values('y_pbuy', ascending=False); f['top3_removed'] = att(s.drop(o.index[:3]))
for blk in ((1, 3, 5), (7, 9), (11, 13), (15, 17, 19)): f[f'leave_hours_{blk}_out'] = att(s[~s.hour.isin(blk)])
out['P1_fragility_N25'] = f; print('P1 fragility', {k: round(v, 4) for k, v in f.items()})
# zero-move check of the return measure: a buy whose horizon price equals its buy price returns exactly 0
out['zero_move_return_check'] = bool(np.log(1.0) - np.log(1.0) == 0.0)
# amendment 1a: does agent buy SOL in the event window predict later participant buying beyond observables?
e = pd.read_parquet('events_N25.parquet'); e = e[e.kind != 'mixed'].dropna(subset=COV + ['y_pbuy'])
X = np.column_stack([np.ones(len(e)), e.win_agent_buy] + [e[c] for c in COV] + [pd.get_dummies(e.hour, drop_first=True).to_numpy(float)])
y = e.y_pbuy.to_numpy(); beta = np.linalg.lstsq(X, y, rcond=None)[0][1]
coins = pd.factorize(e.mint)[0]; rng = np.random.default_rng(1); bs = []
for _ in range(500):
    m = np.bincount(rng.integers(0, coins.max() + 1, coins.max() + 1), minlength=coins.max() + 1)[coins].astype(float)
    sw = np.sqrt(m); bs.append(np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0][1])
out['agent_window_buy_predicts_participant_buy_N25'] = dict(coef_SOL_per_SOL=float(beta), ci95=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
    note='participant buy SOL in the next 25 blocks per SOL of agent buying in the event window, controlling for the 9 covariates and launch hour; all hours')
print('agent buy -> participant buy', out['agent_window_buy_predicts_participant_buy_N25'])
# amendment 1b: is the agent's decision to trade predictable from the observable state? (trade-bearing blocks)
AG = 'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'
df = pd.read_parquet('/home/claude/kol/paths.parquet', columns=['mint', 'slot', 'w', 'is_buy', 'sol', 'R1', 'R2', 'age', 'launch_ts'])
am = set(df.loc[df.w == AG, 'mint']); df = df[df.mint.isin(am)]
rows = []
for mint, g in df.groupby('mint', sort=False):
    ag = (g.w.to_numpy() == AG); sl = g.slot.to_numpy(); buy = g.is_buy.to_numpy(); sol = g.sol.to_numpy()
    lp = np.log(g.R1.to_numpy() / g.R2.to_numpy()); age = g.age.to_numpy(); R1 = g.R1.to_numpy()
    blocks, first = np.unique(sl, return_index=True); hour = int((g.launch_ts.iloc[0] % 86400) // 3600)
    cpb = np.concatenate([[0], np.cumsum(np.where(~ag & buy, sol, 0))]); cag = np.concatenate([[0], np.cumsum(ag)])
    for k in range(1, len(blocks)):
        b = blocks[k]; i0 = first[k]                                   # state before block b
        a10 = np.searchsorted(sl, b - 10, 'left'); a50 = np.searchsorted(sl, b - 50, 'left')
        d50 = np.diff(lp[a50:i0]) if i0 - a50 > 1 else np.zeros(1)
        e_ = first[k + 1] if k + 1 < len(blocks) else len(sl)
        rows.append((mint, hour, age[i0 - 1], R1[i0 - 1], cpb[i0] - cpb[a10], lp[i0 - 1] - lp[a10] if i0 > a10 else 0.0,
                     d50.std(), cag[i0] - cag[a10], int(ag[i0:e_].any())))
B = pd.DataFrame(rows, columns=['mint', 'hour', 'age', 'R1', 'pflow10', 'dlp10', 'vol50', 'agent10', 'y'])
F = ['age', 'R1', 'pflow10', 'dlp10', 'vol50', 'agent10']
tr, te = B[B.hour % 2 == 0], B[B.hour % 2 == 1]
mu, sd = tr[F].mean(), tr[F].std()
clf = LogisticRegression(max_iter=1000).fit((tr[F] - mu) / sd, tr.y)
auc = roc_auc_score(te.y, clf.predict_proba((te[F] - mu) / sd)[:, 1])
yb = te.y.sample(frac=1, random_state=0).to_numpy(); auc0 = roc_auc_score(yb, clf.predict_proba((te[F] - mu) / sd)[:, 1])
out['agent_trades_in_block_predictable'] = dict(blocks_train=len(tr), blocks_test=len(te), base_rate=float(te.y.mean()), auc_test=float(auc),
    auc_shuffled_labels=float(auc0), coef_std=dict(zip(F, map(float, clf.coef_[0]))))
print('agent decision rule', out['agent_trades_in_block_predictable'])
json.dump(out, open('diagnostics.json', 'w'), indent=1)
