"""Common evidence interface and append-only store (Meme Intelligence Engine).

Design rules (referee, 30 Nov):
* `source_ts` (when the platform says the item was created or ranked) and `observed_ts` (when *we*
  could have seen it) are separate fields. Every query is by observed_ts. source_ts is never used
  to make an item visible earlier than it was observed.
* Engagement counts are snapshots: each snapshot is stored with its own observed_ts and is never
  overwritten. A count is only known from its first snapshot onward; nothing is back-filled.
* Authors are stored as salted hashes (author_key); raw handles are not stored by the engine.
Concept borrowed from harken (content-hash ids, normalised record, source isolation); code is ours.
"""
from __future__ import annotations
import hashlib, json, sqlite3
from dataclasses import dataclass, field, asdict
from typing import Optional, Iterable


@dataclass
class Evidence:
    source: str                    # platform: tiktok, x, discord, dexscreener, youtube, ...
    adapter: str                   # adapter name + version
    kind: str                      # post | ranking | profile | meta | manual
    text: str
    observed_ts: int               # unix seconds we could see it (required)
    source_ts: Optional[int] = None
    source_item_id: Optional[str] = None
    community: Optional[str] = None
    author_key: Optional[str] = None
    url: Optional[str] = None
    metrics: dict = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)
    availability: str = "observed"  # observed | assumed (e.g. historical dataset without scrape time)

    @property
    def item_id(self) -> str:
        basis = f"{self.source}\0{self.source_item_id}" if self.source_item_id else \
                f"{self.source}\0{self.community}\0{self.author_key}\0{self.text}\0{self.source_ts}"
        return hashlib.sha256(basis.encode()).hexdigest()[:24]


def hash_author(raw: Optional[str], salt: str) -> Optional[str]:
    if not raw:
        return None
    return hashlib.sha256((salt + "\0" + raw.strip().lower()).encode()).hexdigest()[:16]


SCHEMA = """
create table if not exists items(
  item_id text primary key, source text, adapter text, kind text, text text,
  first_observed_ts integer, source_ts integer, source_item_id text, community text,
  author_key text, url text, provenance text, availability text);
create table if not exists snapshots(
  item_id text, observed_ts integer, metrics text, primary key(item_id, observed_ts));
create index if not exists i_obs on items(first_observed_ts);
"""


class EvidenceStore:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def add(self, e: Evidence) -> bool:
        """Insert; returns True if the item is new. Re-observations add a metric snapshot only."""
        iid = e.item_id
        cur = self.db.execute("select first_observed_ts from items where item_id=?", (iid,)).fetchone()
        new = cur is None
        if new:
            self.db.execute("insert into items values(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (iid, e.source, e.adapter, e.kind, e.text, e.observed_ts, e.source_ts,
                             e.source_item_id, e.community, e.author_key, e.url,
                             json.dumps(e.provenance, sort_keys=True), e.availability))
        elif e.observed_ts < cur[0]:
            raise ValueError("re-observation earlier than first observation: feed out of order")
        if e.metrics:
            self.db.execute("insert or ignore into snapshots values(?,?,?)",
                            (iid, e.observed_ts, json.dumps(e.metrics, sort_keys=True)))
        return new

    def add_many(self, es: Iterable[Evidence]) -> int:
        n = sum(self.add(e) for e in es)
        self.db.commit()
        return n

    def visible(self, t: int, since: Optional[int] = None):
        """Items first observed at or before t (and after `since`), each with its latest snapshot <= t."""
        q = ("select i.*, (select metrics from snapshots s where s.item_id=i.item_id and s.observed_ts<=? "
             "order by s.observed_ts desc limit 1) from items i where i.first_observed_ts<=?")
        args = [t, t]
        if since is not None:
            q += " and i.first_observed_ts>?"; args.append(since)
        q += " order by i.first_observed_ts, i.item_id"
        cols = ["item_id", "source", "adapter", "kind", "text", "first_observed_ts", "source_ts", "source_item_id",
                "community", "author_key", "url", "provenance", "availability", "metrics"]
        out = []
        for r in self.db.execute(q, args):
            d = dict(zip(cols, r)); d["metrics"] = json.loads(d["metrics"]) if d["metrics"] else None
            out.append(d)
        return out

    def snapshots(self, item_id: str, t: int):
        return [(o, json.loads(m)) for o, m in self.db.execute(
            "select observed_ts, metrics from snapshots where item_id=? and observed_ts<=? order by observed_ts",
            (item_id, t))]
