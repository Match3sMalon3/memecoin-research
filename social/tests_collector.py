"""Offline tests for the DexScreener collector (fixtures, no network). Run: python3 -m social.tests_collector"""
import json, os, tempfile, urllib.error
from social.dexscreener_collector import Collector, ENDPOINTS

PROFILE = {"url": "https://dexscreener.com/solana/abc", "chainId": "solana", "tokenAddress": "abcpump",
           "description": "a frog", "links": [{"type": "twitter", "url": "https://x.com/frog"}]}
META = {"slug": "frogs", "name": "Frogs", "tokenCount": 12, "marketCap": 1e6}


def fake_fetch_factory(fail=None):
    def f(path):
        if fail and path == fail:
            raise urllib.error.HTTPError(path, 429, "rate", None, None)
        if path == ENDPOINTS["metas_trending"]:
            return 200, [META]
        return 200, [PROFILE]
    return f


def lines(p):
    return [json.loads(x) for x in open(p)] if os.path.exists(p) else []


def t01_dedup_and_snapshot():
    d = tempfile.mkdtemp()
    clock = iter(range(1792022400000, 1792022400000 + 10 ** 6, 100)).__next__
    c = Collector(d, fetch=fake_fetch_factory(), clock=clock)
    c.poll(); c.poll()
    day = os.path.join(d, "2026-10-15")
    items = lines(os.path.join(day, "items.jsonl"))
    polls = lines(os.path.join(day, "polls.jsonl"))
    assert len(polls) == 2 * len(ENDPOINTS)
    non_meta = [i for i in items if i["endpoint"] != "metas_trending"]
    assert len(non_meta) == len(ENDPOINTS) - 1            # each body stored once per endpoint
    assert len([i for i in items if i["endpoint"] == "metas_trending"]) == 2   # metas in full every poll
    assert all(p["ids"] for p in polls)


def t02_errors_recorded_not_fatal():
    d = tempfile.mkdtemp()
    c = Collector(d, fetch=fake_fetch_factory(fail=ENDPOINTS["ads_latest"]),
                  clock=iter(range(1792022400000, 1792022400000 + 10 ** 6, 100)).__next__)
    import social.dexscreener_collector as m
    orig = m.time.sleep; m.time.sleep = lambda s: None
    try:
        rec = c.poll()
    finally:
        m.time.sleep = orig
    ads = [r for r in rec if r["endpoint"] == "ads_latest"][0]
    assert ads["status"] == 429 and ads["n"] == 0


def t03_observed_time_monotone():
    d = tempfile.mkdtemp()
    c = Collector(d, fetch=fake_fetch_factory(), clock=iter(range(1792022400000, 1792022400000 + 10 ** 6, 100)).__next__)
    rec = c.poll()
    obs = [r["observed_ms"] for r in rec]
    assert obs == sorted(obs) and all(r["observed_ms"] >= r["request_ms"] for r in rec)


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
