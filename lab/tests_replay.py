"""Tests for narrative/stream.py and lab/blind_replay.py. Run: python3 -m lab.tests_replay"""
import random
import duckdb
from narrative.families import Launch, track
from narrative.stream import FamilyTracker
from lab.blind_replay import BlindReplay, Locked

DAY0 = 1792022400


def t01_stream_equals_frozen_synthetic():
    rng = random.Random(3)
    vocab = ["peanut", "moodeng", "dacity", "audacity", "ukon", "hood", "teddy", "test", "1"]
    ls = [Launch(100 + i, 1000 + i, 0, f"M{i}", rng.choice(vocab) + rng.choice(["", " coin"]), rng.choice(vocab))
          for i in range(500)]
    ft = FamilyTracker()
    assert [ft.add(l) for l in ls] == track(ls)


def t02_stream_equals_frozen_real():
    df = duckdb.sql("select ts, slot, idx, mint, name, symbol from '/home/claude/kol/oct/launches.parquet'").fetchall()
    ls = sorted([Launch(int(a), int(b), int(c), d, e if isinstance(e, str) else None, f if isinstance(f, str) else None)
                 for a, b, c, d, e, f in df], key=lambda l: (l.slot, l.idx, l.mint))
    ft = FamilyTracker()
    assert [ft.add(l) for l in ls] == track(ls)


def t03_stream_rejects_out_of_order():
    ft = FamilyTracker(); ft.add(Launch(10, 5, 0, "a", "x y z", "XYZ"))
    try:
        ft.add(Launch(9, 4, 0, "b", "xyz", "XYZ")); raise AssertionError
    except ValueError:
        pass


def t04_replay_never_shows_future_and_locks_outcomes():
    r = BlindReplay(DAY0 + 6 * 3600, DAY0 + 6 * 3600 + 600, mode="information", delay_s=8)
    seen = 0
    for k in range(1, 11):
        out = r.advance(DAY0 + 6 * 3600 + 60 * k)
        seen += len(out["trades"])
        assert all(t[0] + 8 <= out["now"] for t in out["trades"])
    assert seen > 0
    try:
        r.advance(r.now - 1); raise AssertionError
    except ValueError:
        pass
    r2 = BlindReplay(DAY0 + 6 * 3600, DAY0 + 6 * 3600 + 120)
    try:
        r2.reveal("select 1"); raise AssertionError
    except Locked:
        pass


def t05_replay_matches_batch_canonical():
    # canonical mode over 10 minutes returns exactly the landed curve rows of that window
    s, e = DAY0 + 12 * 3600, DAY0 + 12 * 3600 + 600
    r = BlindReplay(s, e, mode="canonical")
    n = 0
    while r.now < e:
        n += len(r.advance(r.now + 37)["trades"])
    m = duckdb.sql(f"select count(*) from '/home/claude/upstream_r3/up*.parquet' where venue='curve' and not failed "
                   f"and ts > {s} and ts <= {e}").fetchall()[0][0]
    assert n == m, (n, m)


def t06_v02_exact_only():
    ls = [Launch(1, 1, 0, "a", "dacity", "DACITY"), Launch(2, 2, 0, "b", "audacity", "AUD"), Launch(3, 3, 0, "c", "Dacity", "DAC")]
    r = [FamilyTracker(contain=False).add(l) for l in []]
    ft = FamilyTracker(contain=False); r = [ft.add(l) for l in ls]
    assert r[1]["family_id"] != r[0]["family_id"] and r[2]["family_id"] == r[0]["family_id"]


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
