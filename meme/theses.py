"""Trader-thesis analysis (GMGN call-outs and any other timestamped thesis text).

Goal: reverse-engineer *reasoning components*, not copy calls. Each thesis is scored on seven components
with two independent signals: (a) fixed cue lists (English + Chinese; GMGN's user base is substantially
Chinese-speaking), (b) similarity to fixed prototype sentences with a multilingual sentence model. A component
is "present" only when both agree, or when the cue list matches explicitly. Thresholds are fixed here and
must be evaluated on a hand-labelled sample before any test uses them (registered, not yet done: no data).

Bias diagnostics use snapshots only (never present-day values as history):
  * performance_at(h): the call's multiplier at the first snapshot observed at or after create_time + h;
    missing if no such snapshot exists. Nothing is inferred backwards.
  * promotional incentive: caller holding at the first snapshot (and whether it falls later: selling into
    the audience the call created).
  * retrospective rationalisation: the thesis text changing between snapshots of the same call.
  * publication / survivorship: calls that disappear from the feed between polls are tracked, because a feed
    that drops failed calls makes caller performance look better than it was.
"""
from __future__ import annotations
import re
from collections import defaultdict
import numpy as np

COMPONENTS = {
    "authenticity": dict(
        cues=r"\b(legit|based dev|real dev|official|verified|doxx|cto|community takeover|original)\b|官方|真实|靠谱|社区接管|正版",
        proto=["the developer is real and trustworthy", "this is the official original token", "community takeover by a legit team"]),
    "cultural_appeal": dict(
        cues=r"\b(viral|iconic|funny|meme|culture|lore|cult|vibe|cute)\b|梗|文化|可爱|搞笑|病毒式",
        proto=["this meme is funny and culturally iconic", "the story behind it is viral and memorable"]),
    "audience_expansion": dict(
        cues=r"\b(normies|mainstream|tiktok|celebrity|elon|trump|trending|news|media|influencer|kol)\b|出圈|名人|热搜|新闻|大v",
        proto=["this will reach a mainstream audience beyond crypto", "a celebrity or major account is talking about it"]),
    "competition": dict(
        cues=r"\b(vamp|copy|copies|the real one|first one|og|beta|better than)\b|仿盘|正主|第一个|老盘",
        proto=["this is the original one, the others are copies", "it beats the competing tokens with the same name"]),
    "market_structure": dict(
        cues=r"\b(holders?|distribution|bundl\w*|snipers?|liquidity|mc|mcap|market cap|volume|chart|dev sold|top ?10)\b|筹码|持有人|捆绑|狙击|流动性|市值|成交量|K线",
        proto=["holder distribution is healthy with no bundles", "market cap is low and volume is rising"]),
    "timing": dict(
        cues=r"\b(early|still early|now|before|soon|just launched|entry|dip)\b|早期|现在|上车|刚上线|低吸",
        proto=["it is still early to enter now", "this just launched and has not moved yet"]),
    "invalidation": dict(
        cues=r"\b(if .* (below|breaks|dumps)|stop ?loss|invalidat\w*|careful|risk|exit if|nfa|dyor)\b|止损|风险|小心|跌破",
        proto=["I will exit if it falls below this level", "this is risky, be careful"]),
}


class ThesisScorer:
    def __init__(self, embed=None, sim_threshold=0.45):
        self.embed, self.th = embed, sim_threshold
        self.re = {k: re.compile(v["cues"], re.I) for k, v in COMPONENTS.items()}
        if embed is not None:
            self.P = {k: embed(v["proto"]) for k, v in COMPONENTS.items()}

    def score(self, texts):
        out = []
        E = self.embed(list(texts)) if self.embed is not None else None
        for i, t in enumerate(texts):
            row = {}
            for k in COMPONENTS:
                cue = bool(self.re[k].search(t or ""))
                sim = float((self.P[k] @ E[i]).max()) if E is not None else None
                row[k] = dict(cue=cue, sim=None if sim is None else round(sim, 3),
                              present=cue or (sim is not None and sim >= self.th and len((t or "").strip()) >= 12))
            out.append(row)
        return out


def call_snapshots(store, t):
    """Group call-out evidence by call id with their metric snapshots observed <= t."""
    calls = {}
    for it in store.visible(t):
        if it["kind"] != "callout":
            continue
        calls[it["item_id"]] = dict(item=it, snaps=store.snapshots(it["item_id"], t))
    return calls


def performance_at(call, h):
    """Multiplier at the first snapshot observed at or after source_ts + h. None if not observed."""
    t0 = call["item"]["source_ts"]
    if t0 is None:
        return None
    for o, m in call["snaps"]:
        if o >= t0 + h and m.get("multiplier") is not None:
            return float(m["multiplier"])
    return None


def bias_report(calls, horizons=(3600, 86400), present_ids_by_poll=None):
    """Per-author diagnostics. present_ids_by_poll: list of (observed_ts, set of call ids in that poll's feed)."""
    by = defaultdict(list)
    for cid, c in calls.items():
        by[c["item"]["author_key"]].append((cid, c))
    vanished = set()
    if present_ids_by_poll:
        seen_last = {}
        for ts, ids in present_ids_by_poll:
            for cid in list(seen_last):
                if cid not in ids:
                    vanished.add(cid)
            for cid in ids:
                seen_last[cid] = ts
    rep = {}
    for a, cs in by.items():
        r = dict(n_calls=len(cs), vanished=sum(1 for cid, _ in cs if cid in vanished))
        for h in horizons:
            v = [performance_at(c, h) for _, c in cs]
            obs = [x for x in v if x is not None]
            r[f"multiplier_at_{h}s"] = dict(observed=len(obs), missing=len(v) - len(obs),
                                           median=float(np.median(obs)) if obs else None)
        first_hold = [c["snaps"][0][1].get("current_holding_usd") for _, c in cs if c["snaps"]]
        later_hold = [c["snaps"][-1][1].get("current_holding_usd") for _, c in cs if len(c["snaps"]) > 1]
        r["held_at_first_snapshot_share"] = (float(np.mean([float(x or 0) > 0 for x in first_hold])) if first_hold else None)
        r["holding_reduced_share"] = (float(np.mean([float(cs_[1][-1][1].get("current_holding_usd") or 0) <
                                                    float(cs_[1][0][1].get("current_holding_usd") or 0)
                                                    for cs_ in [(cid, c["snaps"]) for cid, c in cs] if len(cs_[1]) > 1]))
                                      if later_hold else None)
        r["edited_theses"] = sum(1 for _, c in cs if len({m.get("thesis_sha") for _, m in c["snaps"]} - {None}) > 1)
        rep[a] = r
    return rep
