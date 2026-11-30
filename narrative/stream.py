"""Streaming (incremental) form of the frozen v0.1 tracker, for the blind replay.

Semantics must equal `narrative.families.track` (frozen, commit 2b07dd4) row for row; the equality is
tested on synthetic data and on all 46,540 real 15 Oct launches (lab/tests_replay.py). families.py is not
modified.
"""
from narrative.families import (Launch, Evidence, Family, norm_key, usable, _evidence_terms,
                                MIN_CONTAIN, WINDOWS)


class FamilyTracker:
    def __init__(self, aliases=None, grow_keys=False, contain=True):
        """contain=True reproduces frozen v0.1; contain=False is tracker v0.2 (exact keys only)."""
        self.aliases = aliases or {}
        self.grow = grow_keys
        self.contain = contain
        self.fams = []
        self.key_index = {}
        self.term_first = {}
        self.term_count = {}
        self.last_key = None
        self.last_ev_ts = None

    def add_evidence(self, e: Evidence):
        if self.last_ev_ts is not None and e.ts < self.last_ev_ts:
            raise ValueError("evidence must arrive in time order")
        self.last_ev_ts = e.ts
        for t in _evidence_terms(e.text):
            self.term_first.setdefault(t, e.ts)
            self.term_count[t] = self.term_count.get(t, 0) + 1

    def add(self, l: Launch) -> dict:
        k_order = (l.slot, l.idx, l.mint)
        if self.last_key is not None and k_order <= self.last_key:
            raise ValueError("launches must arrive in (slot, idx, mint) order")
        self.last_key = k_order
        # NOTE: evidence must have been added only with ts < l.ts (the replay guarantees this)
        keys = {k for k in (norm_key(l.symbol), norm_key(l.name)) if usable(k)}
        for k in list(keys):
            if k in self.aliases and l.ts > self.aliases[k][1]:
                keys.add(self.aliases[k][0])
        matched = set()
        for k in keys:
            if k in self.key_index:
                matched.add(self.key_index[k])
            if self.contain and len(k) > MIN_CONTAIN:
                for i in range(len(k)):
                    for j in range(i + MIN_CONTAIN, len(k) + 1):
                        if (j - i) < len(k) and k[i:j] in self.key_index:
                            matched.add(self.key_index[k[i:j]])
        ev_first, ev_n = None, 0
        for k in keys:
            cands = [k] + ([k[i:j] for i in range(len(k)) for j in range(i + MIN_CONTAIN, len(k) + 1)
                            if (j - i) < len(k)] if len(k) > MIN_CONTAIN else [])
            for c in cands:
                if c in self.term_first:
                    ev_first = self.term_first[c] if ev_first is None else min(ev_first, self.term_first[c])
                    ev_n += self.term_count[c]
        row = dict(slot=l.slot, idx=l.idx, ts=l.ts, mint=l.mint, name=l.name, symbol=l.symbol,
                   keys="|".join(sorted(keys)), family_id=None, rank_in_family=None,
                   family_first_ts=None, family_first_mint=None, secs_since_family_first=None,
                   also_matches="", evidence_first_ts=ev_first,
                   evidence_lead_s=(None if ev_first is None else l.ts - ev_first), evidence_n_prior=ev_n)
        for w in WINDOWS:
            row[f"family_n_prior_{w}s"] = None
        if not keys:
            return row
        if matched:
            fid = min(matched); f = self.fams[fid]
            row["also_matches"] = "|".join(str(m) for m in sorted(matched - {fid}))
        else:
            fid = len(self.fams); f = Family(fid=fid, first_ts=l.ts, first_mint=l.mint); self.fams.append(f)
        row.update(family_id=fid, rank_in_family=len(f.member_ts) + 1, family_first_ts=f.first_ts,
                   family_first_mint=f.first_mint, secs_since_family_first=l.ts - f.first_ts)
        for w in WINDOWS:
            row[f"family_n_prior_{w}s"] = sum(1 for t in f.member_ts if l.ts - w <= t)
        f.member_ts.append(l.ts)
        if self.grow or len(f.member_ts) == 1:
            for k in keys:
                f.keys.add(k); self.key_index.setdefault(k, fid)
        return row
