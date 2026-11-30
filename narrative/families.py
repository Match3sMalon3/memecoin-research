"""Narrative-family / vamping tracker (prototype component, Spyzer branch SG cycle 1).

Purpose
-------
Given a time-ordered stream of token launches (name, symbol) and, optionally, timestamped
narrative evidence (any text with a timestamp: posts, headlines, chat messages), assign each
launch to a *narrative family* and compute features describing that family **as it was known
at the launch's own moment**.

Information-availability contract (the property the tests enforce)
------------------------------------------------------------------
* A launch is processed in order of (slot, idx). Its family assignment and every feature use
  only launches strictly earlier in that order and evidence with ts strictly earlier than the
  launch's ts.
* Past assignments are never rewritten. If a later launch bridges two families, the families are
  NOT merged; the launch joins the earliest-created matching family and records the others in
  `also_matches`. Consequence: running on any prefix of the stream gives identical rows for that
  prefix (prefix invariance).
* Output is deterministic for a given input set, irrespective of input list order.

Matching rule (deliberately simple and auditable; v0)
-----------------------------------------------------
1. Normalise name and symbol: NFKD, strip accents, lowercase, drop non-alphanumerics, drop
   leading '$'/'@', strip affix words (coin, token, official, the, real, on sol, ...).
2. Keys = {symbol key, name key}; keys shorter than MIN_KEY or in DEGENERATE are discarded.
   A launch with no usable key is 'unassignable' (family_id None).
3. A launch matches a family if one of its keys equals a family key, or (containment) one of its
   keys contains a family key of length >= MIN_CONTAIN. Containment is one-directional by design
   (later, longer names contain the earlier core term: 'dacity' -> 'audacitydacity').

Known limitation stated up-front: string similarity cannot detect a *correctly named* rival with a
different string (the guide's Japanese-ape example, p.33). That case needs evidence, which this
module accepts through `Evidence` and exposes as the alias mechanism `aliases`.
"""
from __future__ import annotations

import unicodedata
import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

MIN_KEY = 3
MIN_CONTAIN = 5
MAX_KEY = 32
AFFIXES = ("official", "coin", "token", "the", "real", "onsol", "solana", "sol", "inu", "ai")
DEGENERATE = {"test", "pls", "plss", "yo", "si", "nga", "wtf", "wtfff", "lol", "new", "coin", "token",
              "meme", "pump", "moon", "gm", "abc", "aaa", "xxx", "idk"}
WINDOWS = (300, 3600, 86400)


def norm_key(s: Optional[str]) -> str:
    if not isinstance(s, str) or not s:
        return ""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower().strip()
    s = re.sub(r"^[\$@#]+", "", s)
    words = re.findall(r"[a-z0-9]+", s)
    # strip affix words at either end (repeatedly), but never strip the last remaining word
    while len(words) > 1 and words[-1] in AFFIXES:
        words.pop()
    while len(words) > 1 and words[0] in AFFIXES:
        words.pop(0)
    k = "".join(words)
    # glued suffixes e.g. 'dacitycoin'
    for a in ("coin", "token", "onsol"):
        if k.endswith(a) and len(k) - len(a) >= MIN_KEY:
            k = k[: -len(a)]
    return k[:MAX_KEY]


def usable(k: str) -> bool:
    return len(k) >= MIN_KEY and not k.isdigit() and k not in DEGENERATE


@dataclass(frozen=True)
class Launch:
    ts: int            # unix seconds (block time)
    slot: int
    idx: int
    mint: str
    name: Optional[str]
    symbol: Optional[str]


@dataclass(frozen=True)
class Evidence:
    ts: int            # unix seconds at which the text became observable to us
    source: str        # e.g. 'x', 'telegram', 'news', 'synthetic'
    text: str


@dataclass
class Family:
    fid: int
    first_ts: int
    first_mint: str
    keys: set = field(default_factory=set)
    member_ts: list = field(default_factory=list)


def _evidence_terms(text: str) -> set:
    words = [norm_key(w) for w in re.findall(r"[\$@#]?[^\s]+", text)]
    words = [w for w in words if w]
    terms = {w for w in words if usable(w)}
    for a, b in zip(words, words[1:]):  # bigrams catch two-word names ('peanut squirrel')
        if usable(a + b):
            terms.add(a + b)
    return terms


def track(launches: Iterable[Launch], evidence: Iterable[Evidence] = (),
          aliases: Optional[dict] = None, grow_keys: bool = False) -> list[dict]:
    """Return one row per launch, in (slot, idx, mint) order.

    grow_keys: if False (default, v0.1) only the founding launch's keys are matchable, which stops
    transitive chain-drift ('monkey' -> 'spacemonkey' -> 'space...'). True reproduces v0 behaviour.
    aliases: optional {key: canonical_key} learned from evidence by a human/analyst *with a
    timestamp*, given as {key: (canonical_key, ts_known)}; applied only to launches with ts > ts_known.
    """
    L = sorted(launches, key=lambda l: (l.slot, l.idx, l.mint))
    E = sorted(evidence, key=lambda e: (e.ts, e.source, e.text))
    aliases = aliases or {}
    ev_terms = [(e.ts, _evidence_terms(e.text)) for e in E]

    fams: list[Family] = []
    key_index: dict[str, int] = {}          # key -> earliest family id holding it
    term_first: dict[str, int] = {}         # evidence term -> first ts (only terms seen so far)
    term_count: dict[str, int] = {}
    ei = 0
    rows = []
    for l in L:
        # admit evidence strictly before this launch
        while ei < len(ev_terms) and ev_terms[ei][0] < l.ts:
            ts, terms = ev_terms[ei]
            for t in terms:
                term_first.setdefault(t, ts)
                term_count[t] = term_count.get(t, 0) + 1
            ei += 1

        keys = {k for k in (norm_key(l.symbol), norm_key(l.name)) if usable(k)}
        for k in list(keys):
            if k in aliases and l.ts > aliases[k][1]:
                keys.add(aliases[k][0])

        matched = set()
        for k in keys:
            if k in key_index:
                matched.add(key_index[k])
            if len(k) > MIN_CONTAIN:
                for i in range(len(k)):
                    for j in range(i + MIN_CONTAIN, len(k) + 1):
                        if (j - i) < len(k) and k[i:j] in key_index:
                            matched.add(key_index[k[i:j]])

        # evidence matching (exact or launch-key-contains-term)
        ev_first, ev_n = None, 0
        for k in keys:
            cands = [k] + ([k[i:j] for i in range(len(k)) for j in range(i + MIN_CONTAIN, len(k) + 1)
                            if (j - i) < len(k)] if len(k) > MIN_CONTAIN else [])
            for c in cands:
                if c in term_first:
                    ev_first = term_first[c] if ev_first is None else min(ev_first, term_first[c])
                    ev_n += term_count[c]

        row = dict(slot=l.slot, idx=l.idx, ts=l.ts, mint=l.mint, name=l.name, symbol=l.symbol,
                   keys="|".join(sorted(keys)), family_id=None, rank_in_family=None,
                   family_first_ts=None, family_first_mint=None, secs_since_family_first=None,
                   also_matches="", evidence_first_ts=ev_first, evidence_lead_s=(
                       None if ev_first is None else l.ts - ev_first), evidence_n_prior=ev_n)
        for w in WINDOWS:
            row[f"family_n_prior_{w}s"] = None

        if not keys:
            rows.append(row)
            continue
        if matched:
            fid = min(matched)
            f = fams[fid]
            row["also_matches"] = "|".join(str(m) for m in sorted(matched - {fid}))
        else:
            fid = len(fams)
            f = Family(fid=fid, first_ts=l.ts, first_mint=l.mint)
            fams.append(f)
        row.update(family_id=fid, rank_in_family=len(f.member_ts) + 1, family_first_ts=f.first_ts,
                   family_first_mint=f.first_mint, secs_since_family_first=l.ts - f.first_ts)
        for w in WINDOWS:
            row[f"family_n_prior_{w}s"] = sum(1 for t in f.member_ts if l.ts - w <= t)
        # state update happens AFTER the row is computed
        f.member_ts.append(l.ts)
        if grow_keys or len(f.member_ts) == 1:
            for k in keys:
                f.keys.add(k)
                key_index.setdefault(k, fid)
        rows.append(row)
    return rows
