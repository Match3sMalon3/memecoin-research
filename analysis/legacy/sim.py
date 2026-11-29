"""Backtest entry/exit rules on 15 Oct 2026 pump.fun bonding-curve trades.

Each strategy: one entry per token at the first moment the entry rule fires,
filled 1s later against the curve's reserves; exit at the first moment the
exit rule fires, filled 1s later. Costs: fee per side + fixed SOL per tx.
"""
import numpy as np, pandas as pd, itertools, time, sys, pickle

SPLIT = pd.Timestamp('2026-10-15 10:00:00', tz='UTC').timestamp()
LAT = 1            # blocks between signal and fill (0 = right behind the trigger in the same block)
STAKE = 0.5        # SOL per trade

def load():
    df = pd.read_parquet('paths.parquet', columns=['mint','ts','slot','is_buy','sol','R1','R2','age','launch_ts','is_dev'])
    toks = []
    for mint, g in df.groupby('mint', sort=False):
        if g.R1.iloc[0] < 20:          # non-standard curve
            continue
        ts = g.ts.to_numpy(float); buy = g.is_buy.to_numpy(); sol = g.sol.to_numpy(float)
        bs = np.where(buy, sol, 0.0); cb = np.concatenate([[0], np.cumsum(bs)])
        # buy SOL in (t-10, t] and (t-20, t-10]
        i10 = np.searchsorted(ts, ts - 10, 'right'); i20 = np.searchsorted(ts, ts - 20, 'right')
        n = np.arange(len(ts)) + 1
        in10 = cb[n] - cb[i10]; prev10 = cb[i10] - cb[i20]
        devsold = np.maximum.accumulate((g.is_dev.to_numpy() & ~buy).astype(np.int8)).astype(bool)
        toks.append(dict(mint=mint, ts=ts, slot=g.slot.to_numpy(np.int64), hour=int((g.launch_ts.iloc[0]%86400)//3600), R1=g.R1.to_numpy(float), R2=g.R2.to_numpy(float),
                         age=g.age.to_numpy(float), in10=in10, prev10=prev10, devsold=devsold,
                         half=1 if g.launch_ts.iloc[0] < SPLIT else 2))
    return toks

def fill_index(slot, k):
    """First trade strictly after k in a block >= slot[k] + LAT."""
    i = max(k + 1, np.searchsorted(slot, slot[k] + LAT, 'left'))
    return i if i < len(slot) else None

def entries(toks, amin, amax, fmin, rising, nodev):
    """Return list of (token, exec_index) for the first trigger per token."""
    out = []
    for t in toks:
        m = (t['age'] >= amin) & (t['age'] < amax) & (t['in10'] >= fmin)
        if rising: m &= t['in10'] >= t['prev10']
        if nodev: m &= ~t['devsold']
        k = np.argmax(m)
        if not m[k]: continue
        j = fill_index(t['slot'], k)
        if j is None: continue
        out.append((t, j))
    return out

SLS = [0.05, 0.10, 0.15, 0.25, 0.40]
TPS = [0.10, 0.25, 0.50, 1.00, 3.00]
TSS = [15, 30, 60, 180, 600]

def exits(ent, fee):
    """For each entry, evaluate every (SL,TP,TS) exit. Returns array [n_entries, len(SLS),len(TPS),len(TSS)] of net SOL."""
    s = STAKE * (1 - fee)
    res = np.empty((len(ent), len(SLS), len(TPS), len(TSS))); half = np.empty(len(ent), int)
    for e, (t, j) in enumerate(ent):
        half[e] = t['half']
        R1, R2, ts = t['R1'], t['R2'], t['ts']
        T = R2[j] * s / (R1[j] + s)                       # tokens received
        R1f, R2f, tsf, slf = R1[j:], R2[j:], ts[j:], t['slot'][j:]
        val = (R1f + s) * T / R2f                          # SOL out if sold at each later state (pre-fee)
        ratio = val / s
        el = tsf - tsf[0]
        nidx = len(tsf)
        def first(mask):
            k = np.argmax(mask); return k if mask[k] else nidx
        ksl = [first(ratio <= 1 - x) for x in SLS]
        ktp = [first(ratio >= 1 + x) for x in TPS]
        kts = [first(el >= x) for x in TSS]
        for a, b, c in itertools.product(range(len(SLS)), range(len(TPS)), range(len(TSS))):
            k = min(ksl[a], ktp[b], kts[c])
            if k >= nidx:                                  # never triggered: exit at last state
                x = nidx - 1
            else:
                x = fill_index(slf, k)
                if x is None: x = nidx - 1
            res[e, a, b, c] = val[x] * (1 - fee) - STAKE - 0.002
    return res, half

if __name__ == '__main__':
    t0 = time.time(); toks = load(); print('tokens', len(toks), f'{time.time()-t0:.0f}s', flush=True)
    pickle.dump(toks, open('toks.pkl', 'wb'))
