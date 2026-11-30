"""Meme Intelligence Engine pipeline: store -> semantic topics -> events -> virality -> alerts -> association.
Integrated with narrative/families.py through the streaming tracker (launch rows carry lexical family)."""
from __future__ import annotations
import numpy as np
import pandas as pd
from meme.evidence import EvidenceStore
from meme.topics import OnlineTopics
from meme.virality import topic_series, emerging_alerts
from meme.association import associate


class Engine:
    def __init__(self, embed, threshold=0.6, store=None):
        self.store = store or EvidenceStore()
        self.topics = OnlineTopics(embed, threshold)
        self.embed = embed
        self.item_topic = {}
        self.events = []          # (topic, ts, unit, community, item_id, metrics)
        self.topic_vecs = {}      # topic -> list of (ts, vec)
        self.topic_texts = {}

    def ingest(self, evidence_iter):
        return self.store.add_many(evidence_iter)

    def build(self, t_end, growth_metric=None):
        """Assign every visible item to a topic in observation order, then turn every observation
        (item first-seen, plus later metric snapshots) into events."""
        items = self.store.visible(t_end)
        self.topics.precompute([i["text"] for i in items])
        for it in items:
            if it["item_id"] in self.item_topic:
                continue
            k, _ = self.topics.assign(it["text"], it["first_observed_ts"])
            self.item_topic[it["item_id"]] = k
            self.topic_vecs.setdefault(k, []).append((it["first_observed_ts"], self.topics.cache[it["text"]]))
            self.topic_texts.setdefault(k, []).append((it["first_observed_ts"], it["text"]))
            unit = it["author_key"] or it["item_id"]
            snaps = self.store.snapshots(it["item_id"], t_end) or [(it["first_observed_ts"], {})]
            for o, m in snaps:
                self.events.append(dict(topic=k, ts=o, unit=unit, community=it["community"], item_id=it["item_id"],
                                        **({growth_metric: m.get(growth_metric)} if growth_metric else {})))
        return pd.DataFrame(self.events)

    def centroid_at(self, k, t):
        vs = [v for ts, v in self.topic_vecs.get(k, []) if ts <= t]
        if not vs:
            return None
        c = np.sum(vs, axis=0); return c / np.linalg.norm(c)

    def series(self, ev, W, t_grid, growth_metric=None):
        nov = {k: self.topics.novelty[k] for k in ev.topic.unique()}
        return topic_series(ev, nov, W, t_grid, growth_metric)

    def associate(self, launches, ev, lookback, theta=0.6):
        te = {k: np.sort(g.ts.values) for k, g in ev.groupby("topic")}
        return associate(launches, te, self.topic_texts, self.centroid_at, self.embed, lookback, theta)
