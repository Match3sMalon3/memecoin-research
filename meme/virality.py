"""Virality measurement beyond sentiment and keyword counts. All metrics at time t use only events
observed <= t. Events: one row per observation (a post, or a ranking appearance snapshot).

Per topic and window end t (window length W):
  volume        events in (t-W, t]
  velocity      volume / W (per day)
  acceleration  velocity(t) - velocity(t-W)
  breadth       distinct independent units in window: author_key for posts; for aggregate rankings
                (no authors) distinct source items (hashtags), reported with breadth_unit
  communities   distinct communities in window; diffusion_entropy (Shannon, bits); new_communities
                (first appearance in this topic)
  novelty       fixed at topic birth: 1 - max cosine to topics existing before it
  persistence   consecutive active windows ending at t
  saturation    repeat share: fraction of window events from units already seen in earlier windows
  metric_growth for snapshot sources: summed change of `growth_metric` between consecutive snapshots of
                the same item, both observed <= t (no inference before the first snapshot)
"""
from __future__ import annotations
import math
import numpy as np
import pandas as pd


def topic_series(ev: pd.DataFrame, novelty: dict, W: int, t_grid, growth_metric=None, tail_windows=6) -> pd.DataFrame:
    """ev columns: topic, ts, unit, community, item_id, [growth_metric]. Returns one row per (topic, t).
    For each topic, rows run from its first event to `tail_windows` windows after its last event."""
    ev = ev.sort_values(["topic", "ts"], kind="stable")
    t_grid = np.asarray(sorted(t_grid))
    rows = []
    for k, g in ev.groupby("topic", sort=True):
        ts = g.ts.values; unit = g.unit.values; comm = g.community.fillna("?").values; iid = g.item_id.values
        gm = g[growth_metric].values if growth_metric else None
        seen_units, seen_comm, last_metric = set(), set(), {}
        prev_vel, persist = 0.0, 0
        t_stop = ts[-1] + tail_windows * W
        for t in t_grid[(t_grid >= ts[0]) & (t_grid <= t_stop)]:
            a, b = np.searchsorted(ts, t - W, "right"), np.searchsorted(ts, t, "right")
            vol = b - a
            vel = vol / (W / 86400)
            wu = unit[a:b]; wc = comm[a:b]
            units = set(wu); cs = set(wc)
            if vol:
                _, cnt = np.unique(wc, return_counts=True); pr = cnt / cnt.sum()
                ent = float(-(pr * np.log2(pr)).sum())
            else:
                ent = 0.0
            rep = (sum(1 for u in wu if u in seen_units) / vol) if vol else None
            growth = None
            if growth_metric:
                growth = 0.0
                for j in range(a, b):
                    m = gm[j]
                    if iid[j] in last_metric and m is not None and not (isinstance(m, float) and math.isnan(m)):
                        growth += m - last_metric[iid[j]]
                for j in range(a, b):
                    if gm[j] is not None:
                        last_metric[iid[j]] = gm[j]
            persist = persist + 1 if vol else 0
            rows.append(dict(topic=k, t=int(t), volume=int(vol), velocity=vel, acceleration=vel - prev_vel,
                             breadth=len(units), communities=len(cs), diffusion_entropy=round(ent, 4),
                             new_communities=len(cs - seen_comm), novelty=novelty.get(k), persistence=persist,
                             saturation=rep, metric_growth=growth, age_windows=int((t - ts[0]) // W)))
            seen_units |= units; seen_comm |= cs; prev_vel = vel
    return pd.DataFrame(rows)


DEFAULT_RULE = dict(max_age_windows=3, min_velocity=None, min_breadth=3, min_communities=2, confirm_windows=3)


def emerging_alerts(series: pd.DataFrame, rule=DEFAULT_RULE, min_velocity=None) -> pd.DataFrame:
    """Flag young, accelerating, broad, multi-community topics. Thresholds are fixed inputs, not tuned.
    Each alert is later scored: confirmed if the topic stays active for `confirm_windows` more windows and
    its velocity later exceeds the velocity at alert time; otherwise a false alert. Topics never alerted
    are kept (they appear in the returned frame with alerted=False) so misses can be counted."""
    nz = series.velocity[series.velocity > 0]
    mv = min_velocity if min_velocity is not None else (nz.quantile(0.75) if len(nz) else 0.0)  # D19 fix: zeros excluded
    out = []
    for k, g in series.sort_values("t").groupby("topic"):
        g = g.reset_index(drop=True)
        hit = g[(g.age_windows <= rule["max_age_windows"]) & (g.velocity >= mv) & (g.acceleration > 0)
                & (g.breadth >= rule["min_breadth"]) & (g.communities >= rule["min_communities"])]
        if hit.empty:
            out.append(dict(topic=k, alerted=False, alert_t=None, confirmed=None,
                            peak_velocity=float(g.velocity.max()), active_windows=int((g.volume > 0).sum())))
            continue
        i = hit.index[0]; after = g.iloc[i + 1:i + 1 + rule["confirm_windows"]]
        conf = bool(len(after) == rule["confirm_windows"] and (after.volume > 0).all()
                    and after.velocity.max() > g.velocity[i])
        out.append(dict(topic=k, alerted=True, alert_t=int(g.t[i]), confirmed=conf,
                        peak_velocity=float(g.velocity.max()), active_windows=int((g.volume > 0).sum())))
    return pd.DataFrame(out)
