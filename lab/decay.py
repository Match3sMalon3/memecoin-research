"""Signal decay, regime change and obsolescence detection (research branch DECAY).

Questions this module answers, always in walk-forward order (never using the future):
  1. Does a model frozen at time T keep its predictive value later? (frozen vs trailing refit)
  2. When did the relationship change? (Page-Hinkley change detector on a daily performance series)
  3. Did the inputs themselves shift? (population stability index, PSI, per feature)
  4. Has a specific signal become obsolete? (its incremental value over a baseline, measured on each new
     day with a bootstrap CI, stays non-positive for k consecutive days after having been positive)
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer


def _model():
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         LogisticRegression(max_iter=500))


def _auc(y, p):
    return roc_auc_score(y, p) if 0 < y.sum() < len(y) else np.nan


def walk_forward(df, day_col, y, features, train_days=7, min_test=200, gap_days=0):
    """For each day d after the first `train_days`: frozen model (fit once on days[0:train_days]) and
    trailing model (refit on the `train_days` days before d). Returns one row per test day."""
    days = sorted(df[day_col].unique())
    first = df[df[day_col].isin(days[:train_days])]
    # gap_days: days between the end of the training window and the test day, so training labels have matured
    frozen = _model().fit(first[features], first[y])
    rows = []
    for i in range(train_days + gap_days, len(days)):
        d = days[i]
        te = df[df[day_col] == d]
        if len(te) < min_test or te[y].nunique() < 2:
            continue
        tr = df[df[day_col].isin(days[i - gap_days - train_days:i - gap_days])]
        trail = _model().fit(tr[features], tr[y])
        pf, pt = frozen.predict_proba(te[features])[:, 1], trail.predict_proba(te[features])[:, 1]
        rows.append(dict(day=d, n=len(te), base_rate=float(te[y].mean()), auc_frozen=_auc(te[y].values, pf),
                         auc_trailing=_auc(te[y].values, pt),
                         brier_frozen=float(np.mean((pf - te[y]) ** 2)), brier_trailing=float(np.mean((pt - te[y]) ** 2))))
    return pd.DataFrame(rows)


def page_hinkley(x, delta=0.005, lam=0.05, direction="down"):
    """Detect a sustained shift in the mean of x. direction='down' detects decreases (e.g. AUC decay).
    Returns indices at which an alarm fires (detector resets after each alarm)."""
    x = np.asarray(x, float)
    if not np.isfinite(x[~np.isnan(x)]).all():
        raise ValueError("page_hinkley: non-finite input")
    x = x[~np.isnan(x)]
    s = -x if direction == "down" else x
    alarms, mean, m, mn, n = [], 0.0, 0.0, 0.0, 0
    for i, v in enumerate(s):
        n += 1; mean += (v - mean) / n
        m += v - mean - delta; mn = min(mn, m)
        if m - mn > lam:
            alarms.append(i); mean, m, mn, n = 0.0, 0.0, 0.0, 0
    return alarms


def psi(expected, actual, bins=10):
    e = pd.Series(expected).dropna(); a = pd.Series(actual).dropna()
    if e.nunique() < 2 or len(a) == 0:
        return np.nan
    qs = np.unique(np.quantile(e, np.linspace(0, 1, bins + 1)))
    pe = np.histogram(e, qs)[0] / len(e); pa = np.histogram(a.clip(qs[0], qs[-1]), qs)[0] / len(a)
    pe, pa = np.clip(pe, 1e-4, None), np.clip(pa, 1e-4, None)
    return float(((pa - pe) * np.log(pa / pe)).sum())


def incremental_by_day(df, day_col, y, base, signal, train_days=7, B=200, seed=0, min_test=200, gap_days=0):
    """Each test day: trailing-window models with and without `signal`; AUC difference with bootstrap CI."""
    rng = np.random.default_rng(seed)
    days = sorted(df[day_col].unique()); rows = []
    for i in range(train_days + gap_days, len(days)):
        te = df[df[day_col] == days[i]]
        if len(te) < min_test or te[y].nunique() < 2:
            continue
        tr = df[df[day_col].isin(days[i - gap_days - train_days:i - gap_days])]
        p0 = _model().fit(tr[base], tr[y]).predict_proba(te[base])[:, 1]
        p1 = _model().fit(tr[base + signal], tr[y]).predict_proba(te[base + signal])[:, 1]
        yt = te[y].values; diffs = []
        for _ in range(B):
            j = rng.integers(0, len(te), len(te))
            if 0 < yt[j].sum() < len(j):
                diffs.append(roc_auc_score(yt[j], p1[j]) - roc_auc_score(yt[j], p0[j]))
        lo, hi = np.percentile(diffs, [2.5, 97.5])
        rows.append(dict(day=days[i], delta_auc=_auc(yt, p1) - _auc(yt, p0), lo=lo, hi=hi))
    return pd.DataFrame(rows)


def obsolescence(inc: pd.DataFrame, k=3):
    """First day on which the signal is declared obsolete: it had at least one day with lo > 0, and then
    k consecutive days with lo <= 0. Returns (day or None, state per day)."""
    was_useful, run, state = False, 0, []
    for r in inc.itertuples():
        if r.lo > 0:
            was_useful, run = True, 0; state.append("useful")
        elif was_useful:
            run += 1; state.append("obsolete" if run >= k else "weakening")
            if run == k:
                return r.day, state + ["obsolete"] * (len(inc) - len(state))
        else:
            state.append("never_useful")
    return None, state


def page_hinkley_calibrated(x, warmup=7, k_sd=0.5, h_sd=5.0, direction="down"):
    """Page-Hinkley on a series standardised by its own warm-up period: delta = k_sd and lambda = h_sd in
    units of the warm-up standard deviation. Alarms only after the warm-up. The uncalibrated version fired
    on ordinary day-to-day noise in the selection lab (found 30 Nov), so this is the default for monitoring."""
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) <= warmup:
        return []
    mu, sd = x[:warmup].mean(), x[:warmup].std(ddof=1) or 1.0
    z = (x - mu) / sd
    return [i for i in page_hinkley(z[warmup:], delta=k_sd, lam=h_sd, direction=direction) for i in [i + warmup]]
