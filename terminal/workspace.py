"""Research workspace: one SQLite file holding the evidence store (meme.evidence schema) plus the
prospective decision ledger. Every paper decision stores the exact information it was made with (hash +
JSON), its horizon, and is resolved only from data observed after decision + horizon."""
from __future__ import annotations
import hashlib, json, sqlite3, time
from meme.evidence import EvidenceStore

LEDGER = """
create table if not exists decisions(
  id integer primary key autoincrement, decided_at integer not null, mint text, policy text, action text,
  size_sol real, info_sha text, info_json text, horizon_s integer, created_wall integer,
  resolved_at integer, outcome_json text);
"""


class Workspace:
    def __init__(self, path=":memory:"):
        self.store = EvidenceStore(path)
        self.db = self.store.db
        self.db.executescript(LEDGER)

    # ---- prospective ledger -------------------------------------------------
    def decide(self, decided_at, mint, policy, action, size_sol, info: dict, horizon_s: int):
        j = json.dumps(info, sort_keys=True, default=str)
        cur = self.db.execute("insert into decisions(decided_at,mint,policy,action,size_sol,info_sha,info_json,horizon_s,created_wall)"
                              " values(?,?,?,?,?,?,?,?,?)", (decided_at, mint, policy, action, size_sol,
                                                              hashlib.sha256(j.encode()).hexdigest()[:16], j, horizon_s, int(time.time())))
        self.db.commit()
        return cur.lastrowid

    def pending(self, now):
        return self.db.execute("select id, decided_at, mint, horizon_s, info_json from decisions where resolved_at is null "
                               "and decided_at + horizon_s <= ?", (now,)).fetchall()

    def resolve(self, now, outcome_fn):
        """outcome_fn(mint, decided_at, horizon_s, now) -> dict or None (None = not yet observable)."""
        n = 0
        for i, d, m, h, _ in self.pending(now):
            o = outcome_fn(m, d, h, now)
            if o is not None:
                self.db.execute("update decisions set resolved_at=?, outcome_json=? where id=?", (now, json.dumps(o), i)); n += 1
        self.db.commit()
        return n

    def decisions(self):
        cols = [c[1] for c in self.db.execute("pragma table_info(decisions)")]
        return [dict(zip(cols, r)) for r in self.db.execute("select * from decisions order by decided_at, id")]
