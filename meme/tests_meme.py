"""Deterministic tests for the Meme Intelligence Engine (synthetic data; hashed n-gram embedder).
Run: python3 -m meme.tests_meme"""
import numpy as np, pandas as pd
from meme.evidence import Evidence, EvidenceStore, hash_author
from meme.topics import OnlineTopics, hashed_ngram_embedder
from meme.engine import Engine
from meme.verification import incremental_value

EMB = hashed_ngram_embedder()
D = 86400


def E(text, obs, src_ts=None, author=None, comm="c1", sid=None, metrics=None):
    return Evidence(source="synthetic", adapter="test", kind="post", text=text, observed_ts=obs, source_ts=src_ts,
                    author_key=hash_author(author, "s") if author else None, community=comm,
                    source_item_id=sid, metrics=metrics or {})


def t01_source_vs_observed_time():
    s = EvidenceStore()
    s.add(E("peanut squirrel", obs=1000, src_ts=10))          # posted long before we saw it
    assert s.visible(999) == []                                # never visible before observation
    assert s.visible(1000)[0]["source_ts"] == 10


def t02_snapshots_not_backfilled():
    s = EvidenceStore()
    s.add(E("moodeng", obs=100, sid="p1", metrics={"likes": 5}))
    s.add(E("moodeng", obs=500, sid="p1", metrics={"likes": 900}))
    assert s.visible(200)[0]["metrics"] == {"likes": 5}        # later count not visible earlier
    assert s.visible(600)[0]["metrics"] == {"likes": 900}
    assert [o for o, _ in s.snapshots(s.visible(600)[0]["item_id"], 600)] == [100, 500]
    try:
        s.add(E("moodeng", obs=50, sid="p1")); raise AssertionError
    except ValueError:
        pass


def t03_dedup():
    s = EvidenceStore()
    assert s.add_many([E("x y", 1, sid="a"), E("x y", 2, sid="a"), E("x y", 3, sid="b")]) == 2


def t04_discovers_unlisted_topics():
    # three narratives never named in advance; noise of unrelated one-offs
    texts = (["giant peanut squirrel"] * 3 + ["peanut squirrel justice", "justice for peanut squirrel"] +
             ["baby hippo moo deng", "moo deng hippo bites", "moodeng hippo"] +
             ["quantum toaster", "zebra lasagna", "orbital kettle"])
    ot = OnlineTopics(EMB, threshold=0.45)
    ks = [ot.assign(t, i)[0] for i, t in enumerate(texts)]
    assert len(set(ks[:5])) == 1 and len(set(ks[5:8])) == 1 and ks[0] != ks[5]
    assert len(set(ks[8:])) == 3 and not (set(ks[8:]) & {ks[0], ks[5]})


def t05_no_lookahead_in_topics_and_series():
    eng = Engine(EMB, 0.45)
    ev = [E("frog king", d * D + 10, author=f"a{d}", comm=f"c{d % 3}") for d in range(10)]
    eng.ingest(ev)
    e1 = eng.build(t_end=5 * D)
    assert e1.ts.max() <= 5 * D
    s = eng.series(e1, D, [D * k for k in range(1, 6)])
    assert s.volume.sum() == len(e1)


def t06_virality_metrics():
    eng = Engine(EMB, 0.45)
    ev = []
    for d, n in enumerate([1, 2, 6, 12, 12, 3]):
        ev += [E("lobster dance", d * D + 100 + j, author=f"u{d}_{j}", comm=f"g{j % (d + 1)}") for j in range(n)]
    eng.ingest(ev); evd = eng.build(t_end=7 * D)
    s = eng.series(evd, D, [D * k for k in range(1, 7)]).set_index("t")
    assert list(s.volume) == [1, 2, 6, 12, 12, 3]
    assert s.acceleration.iloc[2] > 0 and s.acceleration.iloc[5] < 0
    assert s.breadth.iloc[3] == 12 and s.communities.iloc[3] == 4
    assert s.persistence.iloc[5] == 6 and s.saturation.iloc[1] == 0.0


def t07_alerts_include_false_and_unalerted():
    eng = Engine(EMB, 0.45)
    ev = []
    for d, n in enumerate([3, 8, 20, 30, 30]):           # real riser
        ev += [E("glorp alien", d * D + 50 + j, author=f"g{d}{j}", comm=f"x{j % 3}") for j in range(n)]
    for d, n in enumerate([3, 9, 0, 0, 0]):               # flash in the pan
        ev += [E("spoon cult", d * D + 60 + j, author=f"s{d}{j}", comm=f"y{j % 3}") for j in range(n)]
    ev += [E("lonely word", 2 * D + 70, author="z")]       # never alerted
    eng.ingest(sorted(ev, key=lambda e: e.observed_ts)); evd = eng.build(6 * D)
    s = eng.series(evd, D, [D * k for k in range(1, 7)])
    a = eng.topics and __import__("meme.virality", fromlist=["x"]).emerging_alerts(s, min_velocity=5)
    m = {eng.topics.birth_text[k]: r for k, r in zip(a.topic, a.to_dict("records"))}
    assert m["glorp alien"]["alerted"] and m["glorp alien"]["confirmed"]
    assert m["spoon cult"]["alerted"] and not m["spoon cult"]["confirmed"]
    assert not m["lonely word"]["alerted"]


def t08_association_lead_and_verification():
    eng = Engine(EMB, 0.45)
    eng.ingest([E("trillions in stablecoin volume", 100, author="a"), E("trillions trillions", 200, author="b"),
                E("cat yoga", 150, author="c")])
    evd = eng.build(10_000)
    rows = eng.associate([dict(mint="T", ts=300, name="TRILLIONS", symbol="TRILL"),
                          dict(mint="U", ts=300, name="Ukon", symbol="UKON"),
                          dict(mint="E", ts=120, name="trillions", symbol="TRL")], evd, lookback=1000, theta=0.3)
    r = {x["mint"]: x for x in rows}
    assert r["T"]["lexical_pass"] and r["T"]["lead_s"] == 200
    assert r["U"]["topic"] is None                          # token with no narrative kept
    assert r["E"]["lead_s"] == 20                           # only evidence before ts=120 counts


def t09_incremental_value_harness():
    rng = np.random.default_rng(0); n = 3000
    b = rng.normal(size=n); z = rng.normal(size=n)
    y1 = (rng.random(n) < 1 / (1 + np.exp(-(0.5 * b + 1.5 * z)))).astype(int)
    y0 = (rng.random(n) < 1 / (1 + np.exp(-(0.5 * b)))).astype(int)
    df = pd.DataFrame(dict(t=np.arange(n), b=b, z=z, y1=y1, y0=y0))
    assert incremental_value(df, "y1", ["b"], ["z"], "t", B=200)["verdict"] == "narrative adds information"
    assert incremental_value(df, "y0", ["b"], ["z"], "t", B=200)["verdict"] != "narrative adds information"


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
