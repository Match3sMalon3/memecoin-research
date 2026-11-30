"""Tests for the consent-gated Discord adapter. Run: python3 -m meme.tests_discord"""
import json, tempfile
from meme.adapters.discord_bot import load_registry, to_evidence
from meme.evidence import EvidenceStore

REG = [{"guild_id": "111", "channels": None, "admin_confirmation": "msg link", "granted_at": 1000,
        "disclosure_url": "https://discord.com/channels/111/1/2"},
       {"guild_id": "222", "channels": ["9"], "admin_confirmation": "msg", "granted_at": 1000,
        "disclosure_url": "u", "withdrawn_at": 5000}]


def reg():
    p = tempfile.mktemp(suffix=".json"); json.dump(REG, open(p, "w")); return load_registry(p)


def M(g, c, ts=2000, **kw):
    d = dict(id=1, guild_id=g, channel_id=c, author_id=42, content="frog szn incoming", created_ts=ts, reactions=3,
             attachments=0, is_bot=False); d.update(kw); return d


def t01_unconsented_guild_dropped():
    assert to_evidence(M("999", "1"), reg(), "s", 2000) is None
    assert to_evidence(M(None, "1"), reg(), "s", 2000) is None          # DMs never ingested


def t02_channel_scope_and_withdrawal():
    r = reg()
    assert to_evidence(M("222", "8"), r, "s", 2000) is None
    assert to_evidence(M("222", "9"), r, "s", 2000) is not None
    assert to_evidence(M("222", "9"), r, "s", 5000) is None             # consent withdrawn
    assert to_evidence(M("111", "5"), r, "s", 999) is None              # before consent


def t03_privacy_fields():
    e = to_evidence(M("111", "5"), reg(), "salt", 2100)
    assert e.author_key and "42" not in e.author_key and e.source_ts == 2000 and e.observed_ts == 2100
    assert e.metrics == {"reactions": 3, "attachments": 0}
    assert to_evidence(M("111", "5", is_bot=True), reg(), "s", 2100) is None


def t04_incomplete_consent_rejected():
    p = tempfile.mktemp(suffix=".json")
    json.dump([{"guild_id": "1", "admin_confirmation": "", "granted_at": 1, "disclosure_url": ""}], open(p, "w"))
    try:
        load_registry(p); raise AssertionError
    except ValueError:
        pass


def t05_reaction_snapshots_kept():
    s = EvidenceStore(); r = reg()
    s.add(to_evidence(M("111", "5", reactions=1), r, "s", 2100))
    s.add(to_evidence(M("111", "5", reactions=40), r, "s", 2700))
    assert s.visible(2200)[0]["metrics"]["reactions"] == 1 and s.visible(2800)[0]["metrics"]["reactions"] == 40


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
