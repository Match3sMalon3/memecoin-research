"""Tests for the integrated terminal. Run: python3 -m terminal.tests_terminal"""
import json, tempfile, os
from terminal.app import demo, status, ingest, theses
from terminal.workspace import Workspace
from social.gmgn_readonly import GMGNReadOnly


def t01_demo_deterministic_and_complete():
    r1, _, d1 = demo(verbose=False); r2, _, d2 = demo(verbose=False)
    assert {k: v for k, v in r1.items() if k != "caller_bias"} == {k: v for k, v in r2.items() if k != "caller_bias"}
    assert r1["decisions"] == r1["resolved"] and r1["buys"] > 0


def t02_decisions_store_information_and_never_use_future_theses():
    _, ws, D = demo(verbose=False)
    for r in D.itertuples():
        info = json.loads(r.info_json)
        assert info["t"] == r.decided_at and r.info_sha
    # the call posted at launch+300 is first observed at +330: visible at +600 decisions, never earlier
    from meme.theses import call_snapshots
    first_call_obs = min(c["item"]["first_observed_ts"] for c in call_snapshots(ws.store, 10 ** 10).values())
    assert all(c["item"]["first_observed_ts"] >= first_call_obs for c in call_snapshots(ws.store, first_call_obs).values())
    assert call_snapshots(ws.store, first_call_obs - 1) == {}


def t03_ledger_resolves_only_after_horizon():
    ws = Workspace()
    i = ws.decide(1000, "M", "p", "buy", 0.5, {"x": 1}, 3600)
    assert ws.resolve(4599, lambda *a: {"net": 1}) == 0 and ws.resolve(4600, lambda *a: {"net": 1}) == 1
    j = ws.decide(5000, "N", "p", "buy", 0.5, {}, 60)
    assert ws.resolve(6000, lambda *a: None) == 0                    # outcome not yet observable -> stays pending


def t04_ingest_gmgn_and_status_and_theses():
    d = tempfile.mkdtemp()
    def fake(method, url, headers, body):
        return 200, {"code": 0, "data": {"list": [{"ulid": "1", "call_wallet": "w", "call_token": "T", "create_time": 1795000000000,
                                                    "call_thesis": {"source_content": "cto legit, holders clean, still early"},
                                                    "multiplier": "1.5", "current_holding_usd": "10"}]}}
    c = GMGNReadOnly("k", d, transport=fake, clock_ms=iter([1795000100000, 1795000100100]).__next__)
    c.callouts()
    db = os.path.join(tempfile.mkdtemp(), "ws.sqlite"); ws = Workspace(db)
    assert ingest(ws, "gmgn", d, "salt") == 1
    s = status(ws); assert s["evidence"][0]["source"] == "gmgn"
    th = theses(ws, 1795000200)
    assert th["calls"] == 1 and th["component_share"]["authenticity"] == 1.0


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
