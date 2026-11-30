"""Launch-selection decision laboratory (integrates tracker, decay monitor and policies; blind, walk-forward).

At each launch the policy sees only its decision-time information: the f10_* early features (state at most
10 s after launch), the creator reputation as of launch, and the lexical-family row computed by the streaming
tracker from earlier launches only. Outcome columns are held by the lab and released to the policy only
after the day that contains the launch has closed. An online decay monitor (Page-Hinkley on the policy's
daily lift) flags when a policy's edge disappears. Infrastructure: produces no verdicts by itself.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from lab.decay import page_hinkley, page_hinkley_calibrated

OUTCOME_COLS = ("graduated", "rugged", "peak_rs", "terminal_rs", "rug_dt_s", "migrate_dt_s")


class Policy:
    name = "base"

    def decide(self, info: pd.DataFrame) -> np.ndarray:  # boolean array, one per row
        raise NotImplementedError

    def learn(self, revealed: pd.DataFrame):
        pass


class NoTrade(Policy):
    name = "no_trade"

    def decide(self, info):
        return np.zeros(len(info), bool)


class AvoidRuggers(Policy):
    """Fixed rule: select launches whose creator has >= 3 earlier resolved launches and rug share < 0.5."""
    name = "avoid_ruggers"

    def decide(self, info):
        return ((info.f10_rep_n.fillna(0) >= 3) & (info.f10_rep_rug.fillna(1) < 0.5)).values


class TrailingLogit(Policy):
    """Refit on the last `days` revealed days; select the top `q` share by predicted probability."""
    name = "trailing_logit"

    def __init__(self, features, target="graduated", days=7, q=0.05):
        self.f, self.t, self.days, self.q, self.hist, self.m = features, target, days, q, [], None

    def learn(self, revealed):
        from lab.decay import _model
        self.hist = (self.hist + [revealed])[-self.days:]
        d = pd.concat(self.hist)
        if d[self.t].nunique() == 2:
            self.m = _model().fit(d[self.f], d[self.t])

    def decide(self, info):
        if self.m is None:
            return np.zeros(len(info), bool)
        p = self.m.predict_proba(info[self.f])[:, 1]
        return p >= np.quantile(p, 1 - self.q)


class SelectionLab:
    def __init__(self, launches: pd.DataFrame, day_col="day", target="graduated"):
        self.L = launches.sort_values(["t0", "mint"]).reset_index(drop=True)
        self.day_col, self.target = day_col, target

    def run(self, policy: Policy, ph_lambda=None):
        rows = []
        for day, g in self.L.groupby(self.day_col, sort=True):
            info = g.drop(columns=[c for c in OUTCOME_COLS if c in g.columns])
            assert not any(c in info.columns for c in OUTCOME_COLS)          # blindness
            sel = np.asarray(policy.decide(info), bool)
            y = g[self.target].values
            base = float(np.nanmean(y)); hit = float(np.nanmean(y[sel])) if sel.any() else np.nan
            rows.append(dict(day=day, n=len(g), selected=int(sel.sum()), base_rate=base, selected_rate=hit,
                             lift=(hit / base) if sel.any() and base > 0 else np.nan))
            policy.learn(g)                                                     # revealed after the day closes
        r = pd.DataFrame(rows)
        lift = r.lift.values
        ll = np.log(np.clip(lift[~np.isnan(lift)], 0.05, None))   # clip: log(0) made the monitor NaN (found in testing)
        alarms = page_hinkley_calibrated(ll) if ph_lambda is None else (page_hinkley(ll, delta=0.01, lam=ph_lambda) if len(ll) else [])
        days_valid = r.day[~r.lift.isna()].tolist()
        return r, [days_valid[a] for a in alarms]
