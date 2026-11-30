"""Narrative-to-token association with independent verification.

For each launch (from the lexical-family stream), candidate topics are those with at least one event
observed in [launch_ts - lookback, launch_ts). Two independent methods:
  semantic : cosine(launch name+symbol embedding, topic centroid as of the launch) >= theta
  lexical  : a normalised launch key equals or contains (>= 4 chars) a normalised key of a topic text
Association is reported with method agreement, lead time, and the topic's virality state at launch.
Narratives with no associated token and tokens with no narrative are kept (unassociated rows)."""
from __future__ import annotations
import numpy as np
from narrative.families import norm_key


def associate(launches, topic_events, topic_texts, centroid_at, embed, lookback=7 * 86400, theta=0.6):
    """launches: iterable of dict(mint, ts, name, symbol). topic_events: dict topic -> sorted np.array of ts.
    topic_texts: dict topic -> list of (ts, text). centroid_at(topic, t) -> unit vector using items <= t."""
    rows = []
    for l in launches:
        lt = l["ts"]
        cand = [k for k, ts in topic_events.items()
                if len(ts) and np.searchsorted(ts, lt, "left") > np.searchsorted(ts, lt - lookback, "left")]
        lab = f"{l.get('name') or ''} {l.get('symbol') or ''}".strip()
        lkeys = {norm_key(l.get("name")), norm_key(l.get("symbol"))} - {""}
        best = None
        if cand and lab:
            v = embed([lab])[0]
            for k in cand:
                c = centroid_at(k, lt - 1)
                if c is None:
                    continue
                s = float(c @ v)
                tk = set()
                for t, x in topic_texts[k]:
                    if t < lt:
                        tk.add(norm_key(x)); tk |= {norm_key(w) for w in x.split() if len(w) >= 4}
                tk -= {""}
                lex = any(a == b or (len(b) >= 4 and b in a) for a in lkeys for b in tk)
                if s >= theta or lex:
                    first = min(t for t, _ in topic_texts[k])
                    r = dict(mint=l["mint"], launch_ts=lt, topic=k, semantic=round(s, 4), semantic_pass=s >= theta,
                             lexical_pass=lex, verified=(s >= theta and lex), lead_s=lt - first)
                    if best is None or (r["verified"], r["semantic"]) > (best["verified"], best["semantic"]):
                        best = r
        rows.append(best or dict(mint=l["mint"], launch_ts=lt, topic=None, semantic=None, semantic_pass=False,
                                 lexical_pass=False, verified=False, lead_s=None))
    return rows
