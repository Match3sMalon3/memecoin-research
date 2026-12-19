"""Synthetic pool-account fixtures. No mainnet access or real trading accounts."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
import q000_pools as pools
import events as E
from public_rpc import Unavailable


def example(i=1):
    creator, base, quote = bytes([7])*32, bytes([8])*32, bytes([9])*32
    index, bump = i.to_bytes(2, "little"), bytes([253])
    seeds = [b"pool", index, creator, base, quote, bump]
    addr = E.b58(hashlib.sha256(b"".join(seeds) + E.b58dec(E.AMM) + b"ProgramDerivedAddress").digest())
    data = base64.b64encode(pools.TAG + bump + index + creator + base + quote).decode()
    return addr, dict(data=[data, "base64"], owner=E.AMM, executable=False), (E.b58(base), E.b58(quote))


class Public:
    peer = "example.test"

    def __init__(self, entries, slot=31):
        self.entries, self.slot, self.calls = entries, slot, 0

    def call(self, method, params):
        keys, config = params
        assert method == "getMultipleAccounts" and 1 <= len(keys) <= 100
        assert config == dict(minContextSlot=30, commitment="finalized", encoding="base64",
                              dataSlice=dict(offset=0, length=107))
        self.calls += 1
        return dict(context={"slot": self.slot}, value=[self.entries.get(k) for k in keys])


class Pools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "q.gz"

    def rows(self, keys, creations=()):
        with gzip.open(self.path, "wt") as dst:
            for key in keys:
                print(json.dumps(dict(k="a", pool=key, s=30)), file=dst)
            for key, (base,quote) in creations:
                print(json.dumps(dict(k="pool", pool=key, bmint=base, qmint=quote, s=28)), file=dst)
        return [self.path]

    def test_pool_requires_program_tag_and_address_binding(self):
        key, state, expected = example()
        self.assertEqual(pools.pair(key, state), expected)
        for value in (None, dict(state, owner=E.PUMP), dict(state, executable=True),
                      dict(state, data=[base64.b64encode(b"x"*107), "base64"]), example(2)[1]):
            with self.assertRaises(ValueError):
                pools.pair(key, value)

    def test_creation_absence_and_conflicts_are_distinct(self):
        a,b,c,d = [example(i) for i in range(1,5)]
        wrong = ("wrong", "wrong")
        files = self.rows([a[0],a[0],b[0],c[0],d[0], "missing"],
                          [(a[0],a[2]), (c[0],wrong), (d[0],wrong), (d[0],d[2])])
        rpc = Public({k:v for k,v,_ in (a,b,c,d)})
        evidence = io.BytesIO()
        result = pools.resolve(files, rpc, evidence)
        self.assertEqual(result["unresolved_pools"],
                         {"missing_account":1, "pair_disagreement":1, "creation_conflict":1})
        self.assertEqual(result["counts"]["verified_trades"], 3)
        self.assertEqual(result["counts"]["trades_with_creation"], 4)
        self.assertEqual(result["counts"]["cross_checked_trades"], 2)
        self.assertEqual(result["counts"]["unresolved_trades"], 3)
        self.assertNotIn(a[0], json.dumps(result))
        rows = [json.loads(line) for line in evidence.getvalue().splitlines()]
        self.assertEqual({r["pool"] for r in rows}, {a[0],b[0]})
        self.assertTrue(all(r["context_slot"] == 31 for r in rows))

    def test_max_request_and_missing_or_stale_data(self):
        states = {key:state for key,state,_ in map(example, range(101))}
        files = self.rows(states)
        res = pools.resolve(files, Public(states))
        self.assertEqual(res["rpc_requests"], 2)
        self.assertEqual(res["counts"]["verified_trades"], 101)
        stale = Public(states, 29)
        def offline(*args):
            raise Unavailable("offline")
        down = Public(states)
        down.call = offline
        for rpc in (stale, down):
            res = pools.resolve(files, rpc)
            self.assertEqual(res["unresolved_pools"], {"unavailable_or_bad_batch":101})
            self.assertEqual(res["counts"]["verified_trades"], 0)


if __name__ == "__main__":
    unittest.main()
