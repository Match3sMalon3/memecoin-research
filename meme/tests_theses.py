"""Tests for meme/theses.py (synthetic; cue layer deterministic, embed layer with hashed embedder).
Run: python3 -m meme.tests_theses"""
from meme.theses import ThesisScorer, call_snapshots, performance_at, bias_report
from meme.evidence import Evidence, EvidenceStore, hash_author
from meme.topics import hashed_ngram_embedder


def C(cid, author, obs, mult, hold, text="cto by legit team, holders clean", src=1000):
    import hashlib
    return Evidence(source="gmgn", adapter="t", kind="callout", text=text, observed_ts=obs, source_ts=src,
                    source_item_id=f"callout:{cid}", author_key=hash_author(author, "s"),
                    metrics=dict(multiplier=mult, current_holding_usd=hold, thesis_sha=hashlib.sha256(text.encode()).hexdigest()[:12]))


def t01_cues_en_zh():
    s = ThesisScorer().score(["Still early, holders look clean, no bundles. exit if it breaks 50k",
                              "社区接管，筹码干净，现在上车", "gm"])
    a, b, c = s
    assert a["timing"]["present"] and a["market_structure"]["present"] and a["invalidation"]["present"]
    assert b["authenticity"]["present"] and b["market_structure"]["present"] and b["timing"]["present"]
    assert not any(v["present"] for v in c.values())


def t02_embed_layer_requires_length():
    s = ThesisScorer(embed=hashed_ngram_embedder(), sim_threshold=0.0).score(["ok"])
    assert not any(v["present"] for v in s[0].values())          # too short for similarity-only presence


def t03_performance_only_from_snapshots():
    st = EvidenceStore()
    st.add(C("a", "w1", 1100, 1.2, 50)); st.add(C("a", "w1", 4700, 3.0, 0)); st.add(C("a", "w1", 90000, 0.4, 0))
    calls = call_snapshots(st, 10 ** 9); c = next(iter(calls.values()))
    assert performance_at(c, 3600) == 3.0                          # first snapshot >= 1000+3600
    assert performance_at(c, 86400) == 0.4
    assert performance_at(c, 10 ** 6) is None                      # never inferred
    calls_early = call_snapshots(st, 2000)
    assert performance_at(next(iter(calls_early.values())), 3600) is None   # not yet observable at t=2000


def t04_bias_report():
    st = EvidenceStore()
    st.add(C("a", "w1", 1100, 1.2, 50)); st.add(C("a", "w1", 4700, 3.0, 0))
    st.add(C("b", "w1", 1200, 1.0, 10, text="first text")); st.add(C("b", "w1", 1300, 1.0, 10, text="edited text"))
    calls = call_snapshots(st, 10 ** 9)
    ids = list(calls)
    rep = bias_report(calls, present_ids_by_poll=[(1100, set(ids)), (5000, {ids[0]})])
    r = next(iter(rep.values()))
    assert r["n_calls"] == 2 and r["vanished"] == 1 and r["edited_theses"] == 1
    assert r["held_at_first_snapshot_share"] == 1.0 and r["holding_reduced_share"] == 0.5


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
