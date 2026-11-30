import numpy as np


def null_share(ts, H=3600):
    """Exposure share when buyers spread evenly over live tokens; token i is live on [t_i, t_i + H)."""
    ts = np.asarray(ts, float); ev = np.unique(np.concatenate([ts, ts + H])); ex = np.zeros(len(ts))
    for a, b in zip(ev[:-1], ev[1:]):
        live = (ts <= a) & (ts + H > a)
        if live.any():
            ex[live] += (b - a) / live.sum()
    return ex / ex.sum()
