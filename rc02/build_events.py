"""RC02 step 1: event, control and covariate tables from the 15 Oct dev data (spec v1 + amendment A1).
No outcome statistic is computed here; outcome columns are stored for later steps.
Output: events_N{10,25,100}.parquet, one row per event/control window."""
import numpy as np, pandas as pd, os, sys
AGENT = 'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'
W, X, SHARE, CTRL, PRE, HOR = 10, 0.10, 0.90, 0.01, 50, 600.0
NS = (10, 25, 100)
P = os.environ.get('PATHS_PARQUET', '../data/derived/oct15/paths.parquet')
C = os.environ.get('COMPLETIONS_PARQUET', '../data/derived/oct15/completions.parquet')

df = pd.read_parquet(P, columns=['mint', 'ts', 'slot', 'idx', 'w', 'is_buy', 'sol', 'R1', 'R2', 'age', 'launch_ts'])
am = set(df.loc[df.w == AGENT, 'mint'])
df = df[df.mint.isin(am)]
comp = pd.read_parquet(C).set_index('mint')['complete_slot'].to_dict()
out = {n: [] for n in NS}

def csum(x): return np.concatenate([[0.0], np.cumsum(x)])

for mint, g in df.groupby('mint', sort=False):
    sl = g.slot.to_numpy(np.int64); ts = g.ts.to_numpy(float); buy = g.is_buy.to_numpy(); sol = g.sol.to_numpy(float)
    ag = (g.w.to_numpy() == AGENT); w = g.w.to_numpy(); age = g.age.to_numpy(float)
    lp = np.log(g.R1.to_numpy(float) / g.R2.to_numpy(float)); R1 = g.R1.to_numpy(float)
    d = np.diff(lp, prepend=lp[0])
    pa = ~ag
    cum = {k: csum(v) for k, v in dict(
        d_ag=np.where(ag, d, 0), d_pa=np.where(pa, d, 0), a_ag=np.where(ag, np.abs(d), 0), a_pa=np.where(pa, np.abs(d), 0),
        pbuy=np.where(pa & buy, sol, 0), psell=np.where(pa & ~buy, sol, 0), pcnt=pa.astype(float), acnt=ag.astype(float),
        abuy=np.where(ag & buy, sol, 0)).items()}
    def rng(s0, s1):  # trade index range for slots in (s0, s1]
        return np.searchsorted(sl, s0, 'right'), np.searchsorted(sl, s1, 'right')
    def S(k, a, b): return cum[k][b] - cum[k][a]
    hour = int((g.launch_ts.iloc[0] % 86400) // 3600); cs = comp.get(mint)
    blocks = np.unique(sl)
    # classify each trade-bearing block b by its window (b-W, b]
    cls = []
    for b in blocks:
        a, e = rng(b - W, b)
        tot = S('d_ag', a, e) + S('d_pa', a, e); absum = S('a_ag', a, e) + S('a_pa', a, e)
        if e - a == 0: cls.append(None); continue
        if abs(tot) < CTRL and absum < CTRL: cls.append('control'); continue      # |sum| and total movement both < 1%
        if abs(tot) >= X and absum > 0:
            sh_ag = S('a_ag', a, e) / absum
            kind = 'rise' if tot > 0 else 'fall'
            if sh_ag >= SHARE: cls.append('agent_' + kind)
            elif sh_ag <= 1 - SHARE: cls.append('participant_' + kind)
            else: cls.append('mixed')
            continue
        cls.append(None)
    for N in NS:
        gap = W + N; taken = []
        last = -10**18
        for b, c in zip(blocks, cls):                                  # pass 1: events, first in time
            if c and c not in ('control',) and b > last:
                taken.append((b, c)); last = b + gap
        busy = [(b, b + gap) for b, _ in taken]
        def free(b):
            return all(not (b0 - gap < b <= b1) for b0, b1 in busy)
        last = -10**18
        for b, c in zip(blocks, cls):                                  # pass 2: controls in the remaining blocks
            if c == 'control' and b > last and free(b):
                taken.append((b, c)); last = b + gap
        for b, c in taken:
            if c == 'mixed':
                out[N].append(dict(mint=mint, hour=hour, b=int(b), kind='mixed')); continue
            a0, a1 = rng(b - W - PRE, b - W)                            # covariates: 50 blocks before the window
            i_b = np.searchsorted(sl, b, 'right') - 1
            r0, r1 = rng(b, b + N)                                      # response window (b, b+N]
            pw = w[a0:a1][pa[a0:a1] & buy[a0:a1]]; ps = sol[a0:a1][pa[a0:a1] & buy[a0:a1]]
            hhi = float(((pd.Series(ps).groupby(pw).sum() / ps.sum()) ** 2).sum()) if ps.sum() > 0 else np.nan
            dd = d[a0:a1]
            rets = []; flag = 0
            for i in range(r0, r1):                                     # P2 path outcome of each participant buy
                if not (pa[i] and buy[i]): continue
                j = np.searchsorted(ts, ts[i] + HOR, 'right') - 1
                rets.append(lp[j] - lp[i]); flag += int(cs is not None and sl[j] >= cs - 0 and j == len(sl) - 1)
            out[N].append(dict(mint=mint, hour=hour, b=int(b), kind=c,
                cov_age=float(age[i_b]), cov_progress=float(R1[i_b]), cov_pflow=S('pbuy', a0, a1), cov_pcount=S('pcnt', a0, a1),
                cov_trend=float(lp[a1 - 1] - lp[a0]) if a1 > a0 else 0.0, cov_vol=float(dd.std()) if len(dd) > 1 else 0.0,
                cov_hhi=hhi, cov_liq=float(R1[i_b]), cov_agent=S('acnt', a0, a1),
                win_agent_buy=S('abuy', *rng(b - W, b)),
                y_pbuy=S('pbuy', r0, r1), y_pnetsell=S('psell', r0, r1) - S('pbuy', r0, r1),
                y_ret_mean=float(np.mean(rets)) if rets else np.nan, y_nbuys=len(rets), y_grad_flag=flag))
for N in NS:
    pd.DataFrame(out[N]).to_parquet(f'events_N{N}.parquet')
    e = pd.DataFrame(out[N]); print(N, e.kind.value_counts().to_dict(), flush=True)
