"""Offline tests for the GMGN read-only adapter (no network). Run: python3 -m social.tests_gmgn"""
import json, os, tempfile
from social.gmgn_readonly import GMGNReadOnly, Bucket, Refused, READ_ROUTES
from meme.adapters.gmgn import read

CALL = {"ulid": "01J", "chain": "sol", "call_wallet": "W1", "call_token": "T1", "call_price": "0.0001", "call_mc": "12000",
        "call_thesis": {"source_content": "dev is based, cto incoming"}, "create_time": 1795000000000,
        "multiplier": "2.5", "token_symbol": "FROG", "is_kol": True, "current_holding_usd": "120", "callback_count": 3}


def fake(calls):
    def t(method, url, headers, body):
        calls.append((method, url, headers, body))
        if "/v1/callout/global" in url:
            return 200, {"code": 0, "data": {"list": [CALL]}}
        return 200, {"code": 0, "data": {}}
    return t


class FakeClock:
    def __init__(self): self.t = 0.0; self.slept = 0.0
    def clock(self): return self.t
    def sleep(self, s): self.t += s; self.slept += s


def t01_refuses_trading_routes():
    c = GMGNReadOnly("k", tempfile.mkdtemp(), transport=fake([]))
    for r in ("/v1/trade/swap", "/v1/trade/multi_swap", "/v1/cooking/create_token", "/v1/trade/follow_wallet", "/v1/x"):
        try:
            c.call(r); raise AssertionError(r)
        except Refused:
            pass
    assert not any(r.startswith(("/v1/trade/", "/v1/cooking/")) for r in READ_ROUTES)


def t02_refuses_when_private_key_present():
    os.environ["GMGN_PRIVATE_KEY"] = "x"
    try:
        GMGNReadOnly("k", tempfile.mkdtemp()); raise AssertionError
    except Refused:
        pass
    finally:
        del os.environ["GMGN_PRIVATE_KEY"]


def t03_auth_shape_and_no_key_on_disk():
    calls = []; d = tempfile.mkdtemp()
    c = GMGNReadOnly("SECRETKEY123", d, transport=fake(calls))
    c.callouts()
    m, url, h, body = calls[0]
    assert m == "POST" and h["X-APIKEY"] == "SECRETKEY123" and "timestamp=" in url and "client_id=" in url
    assert "X-Signature" not in h
    for root, _, fs in os.walk(d):
        for f in fs:
            assert "SECRETKEY123" not in open(os.path.join(root, f)).read()


def t04_leaky_bucket():
    fc = FakeClock(); b = Bucket(5, 5, clock=fc.clock, sleep=fc.sleep)
    for _ in range(5):
        b.take(3)          # 15 units at 5/s with capacity 5 -> must wait about (15-5)/5 = 2 s, more with discreteness
    assert fc.slept >= 2.0 - 1e-9
    try:
        b.take(10); raise AssertionError
    except Refused:
        pass


def t05_callout_to_evidence_snapshot_semantics():
    d = tempfile.mkdtemp()
    c = GMGNReadOnly("k", d, transport=fake([]), clock_ms=iter([1795000100000, 1795000100500, 1795000700000, 1795000700400]).__next__)
    c.callouts(); c.callouts()
    ev = list(read(d, "salt"))
    assert len(ev) == 2 and ev[0].item_id == ev[1].item_id            # same call-out, two snapshots
    e = ev[0]
    assert e.source_ts == 1795000000 and e.observed_ts == 1795000100 and e.kind == "callout"
    assert e.author_key and e.author_key != "W1" and e.metrics["multiplier"] == "2.5"
    assert e.provenance["call_mc"] == "12000"


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
