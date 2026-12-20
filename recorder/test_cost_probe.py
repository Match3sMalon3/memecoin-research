"""Q000 transaction evidence tests. Synthetic identifiers only."""
import gzip
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "validation"))
import q000_cost_probe as probe
import events


def ix(program, data, accounts=()):
    return dict(programIdIndex=program, data=events.b58(data), accounts=list(accounts))


def fixture():
    keys = ["payer", probe.SYSTEM, "trader", probe.COMPUTE]
    tip = next(iter(probe.JITO))
    tx = {"transaction": {"message": {"accountKeys": keys, "instructions": []},
                          "signatures": ["sig"]}, "slot": 9, "version": 0,
          "meta": {"err": None, "fee": 5002, "innerInstructions": [],
                   "loadedAddresses": {"writable": [tip]},
                   "preBalances": [10000, 1, 2, 3, 4], "postBalances": [4997, 1, 2, 3, 5]}}
    return tx, keys + [tip], tx["transaction"]["message"]["instructions"]


class CostTests(unittest.TestCase):
    def test_priority_is_ceiling_on_requested_units(self):
        tx, keys, instructions = fixture()
        instructions.extend([ix(3, struct.pack("<BI", 2, 200_000)),
                             ix(3, struct.pack("<BQ", 3, 6))])
        self.assertEqual(probe.priority(tx, keys), 2)
        tx["version"] = 1
        self.assertIsNone(probe.priority(tx, keys))

    def test_unknown_price_split_stays_unknown(self):
        tx, keys, instructions = fixture()
        self.assertEqual(probe.priority(tx, keys), 0)
        instructions.append(ix(3, struct.pack("<BQ", 3, 6)))
        self.assertIsNone(probe.priority(tx, keys))
        instructions.append(ix(3, struct.pack("<BI", 2, 1_000_000)))
        tx["meta"]["fee"] = 1
        self.assertIsNone(probe.priority(tx, keys))

    def test_v1_direct_lamports_distinguish_unset_and_missing(self):
        tx, keys, _ = fixture()
        tx["version"] = 1
        msg = tx["transaction"]["message"]
        msg["header"] = {"numRequiredSignatures": 1}
        for config in (None, {}, {"priorityFee": -1}, {"priorityFee": "2"},
                       {"priorityFee": True}, {"priorityFee": 5003}):
            msg["transactionConfig"] = config
            self.assertIsNone(probe.priority(tx, keys))
        msg["transactionConfig"] = {"priorityFee": None}
        self.assertEqual(probe.priority(tx, keys), 0)
        msg["transactionConfig"] = {"priorityFee": 2, "computeUnitLimit": 900000}
        self.assertEqual(probe.priority(tx, keys), 2)
        result = probe.evidence(tx, 9, "sig", "c", {"trader"})
        self.assertEqual(result["v1_priority_available"], 1)
        self.assertEqual(result["priority_cross_checks"], 1)
        self.assertEqual(result["priority_disagreements"], 0)
        tx["meta"]["fee"] += 1
        self.assertEqual(probe.evidence(tx, 9, "sig", "c", {"trader"})["priority_disagreements"], 1)

    def test_conditional_fee_residual_excludes_precompiles_and_unknown_versions(self):
        tx, keys, _ = fixture()
        self.assertIsNone(probe.fee_residual(tx, keys))
        tx["transaction"]["message"]["header"] = {"numRequiredSignatures": 1}
        self.assertEqual(probe.fee_residual(tx, keys), 2)
        self.assertIsNone(probe.fee_residual(tx, keys + [next(iter(probe.PRECOMPILES))]))
        tx["version"] = 1
        self.assertEqual(probe.fee_residual(tx, keys), 2)
        tx["version"] = 2
        self.assertIsNone(probe.priority(tx, keys))
        self.assertIsNone(probe.fee_residual(tx, keys))

    def test_tip_is_not_charged_on_failure(self):
        tx, keys, instructions = fixture()
        instructions.append(ix(1, struct.pack("<IQ", 2, 1), [0,4]))
        self.assertEqual(probe.tip_transfers(tx, keys), [("payer", 1)])
        tx["meta"]["err"] = "failed"
        tx["meta"]["postBalances"][0] = 4998
        self.assertEqual(probe.tip_transfers(tx, keys), [])
        result = probe.evidence(tx, 9, "sig", "fail", set())
        self.assertEqual(result["failed_payer_delta_equals_negative_fee"], 1)

    def test_payer_sponsorship_and_inner_tip_are_distinct(self):
        tx, keys, _ = fixture()
        tx["meta"]["innerInstructions"] = [{"instructions": [ix(1, struct.pack("<IQ", 2, 1), [2,4])]}]
        result = probe.evidence(tx, 9, "sig", "c", {"trader"})
        self.assertFalse(result["single_event_user_is_payer"])
        self.assertFalse(result["single_event_user_signed"])
        self.assertTrue(result["observed_transfer_from_nonpayer"])
        self.assertTrue(result["observed_jito_transfer"])
        self.assertEqual(probe.tip_transfers(tx, keys), [("trader", 1)])
        tx["meta"]["innerInstructions"] = None
        self.assertIsNone(probe.tip_transfers(tx, keys))

    @staticmethod
    def page(slot, prefix="sig"):
        return [dict(signature=f"{prefix}-{i}", slot=slot) for i in range(1000)]

    def test_history_checks_slot_and_requires_a_later_anchor(self):
        rpc = Mock()
        def query(target=("sig", 9)):
            return probe.history(rpc, "payer", [target], (12, "later"), 1)[target]
        self.assertEqual(query(("sig", 12)), ("no_later_anchor", 0))
        rpc.call.assert_not_called()
        rpc.call.return_value = [dict(signature="sig", slot=9)]
        self.assertEqual(query(), ("found", 1))
        rpc.call.assert_called_once_with("getSignaturesForAddress", ["payer", dict(
            commitment="finalized", before="later", limit=1000)])
        rpc.call.return_value = [dict(signature="sig", slot=8)]
        self.assertEqual(query(), ("slot_mismatch", 1))
        rpc.call.return_value = self.page(9)
        self.assertEqual(query(), ("page_exhausted", 1))
        rpc.call.return_value = []
        self.assertEqual(query(), ("missing", 1))
        rpc.call.side_effect = probe.Unavailable()
        self.assertEqual(query(), ("unavailable", 1))

    def test_page_turn_at_equal_slot_and_shared_targets(self):
        rpc = Mock()
        rpc.call.side_effect = [self.page(9), [dict(signature="target", slot=9)]]
        targets = [("sig-798", 9), ("target", 9), ("older", 8), ("other", 10)]
        results = probe.history(rpc, "payer", targets, (12, "later"), 3)
        self.assertEqual([results[t] for t in targets], [
            ("found", 1), ("found", 2), ("missing", 2), ("missing", 1)])
        self.assertEqual(rpc.call.call_count, 2)
        rpc.call.assert_called_with("getSignaturesForAddress", ["payer", dict(
            commitment="finalized", before="sig-999", limit=1000)])

    def test_history_limits_and_failures_never_erase_an_earlier_match(self):
        for failure, expected in [(self.page(9), "malformed"), (probe.Unavailable(), "unavailable"),
                                  (self.page(9, "second"), "page_exhausted")]:
            rpc = Mock()
            rpc.call.side_effect = [self.page(10), failure]
            results = probe.history(rpc, "p", [("sig-9", 10), ("tail", 8)], (12, "top"), 2)
            self.assertEqual(results["sig-9", 10], ("found", 1))
            self.assertEqual(results["tail", 8], (expected, 2))
        for pages in (0, 11):
            with self.assertRaises(ValueError):
                probe.history(rpc, "p", [], (12, "top"), pages)

    def test_history_rejects_invalid_pages_and_regressing_cursor(self):
        good = dict(signature="sig", slot=9)
        for malformed in (None, {}, [good] * 1001, [good, good], [{}], [dict(signature="", slot=9)],
                          [good, dict(signature="b", slot=10)], [dict(signature="top", slot=11)],
                          [dict(signature="b", slot=True)], [dict(signature="b", slot=13)]):
            rpc = Mock()
            rpc.call.return_value = malformed
            self.assertEqual(probe.history(rpc, "p", [("sig", 9)], (12, "top"), 1)["sig", 9],
                             ("malformed", 1))

    def test_history_shares_address_requests_across_roles_and_kinds(self):
        from collections import Counter
        rpc = Mock()
        rpc.call.side_effect = [self.page(11), [dict(signature="target", slot=9)]]
        groups = {"p": {("target", 9): [("c", "payer"), ("c", "user"), ("a", "payer")]}}
        report = {"c": Counter(), "a": Counter()}
        probe.check_histories(rpc, groups, (12, "later"), 5, report)
        self.assertEqual(rpc.call.call_count, 2)
        self.assertEqual(report["c"]["user_history_found_on_page_2"], 1)
        self.assertEqual(report["a"]["payer_history_found"], 1)
        self.assertEqual(report["c"]["payer_history_needed_pagination"], 1)

    def test_payer_and_event_user_lookups_do_not_collapse_distinct_keys(self):
        rpc = Mock(peer="test", calls=0)
        tx, _, _ = fixture()
        def answer(method, params):
            if method == "getTransaction":
                if params[0] == "later":
                    raise probe.Unavailable()
                return tx
            if params[0] == "payer":
                return []
            return [dict(signature="sig", slot=9)]
        rpc.call.side_effect = answer
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "dev.gz"
            with gzip.open(f, "wt") as out:
                for s, g in [(9,"sig"),(20,"later")]:
                    print(json.dumps(dict(k="c", user="trader", s=s, g=g)), file=out)
            counts = probe.probe([f], 2, rpc, history_pages=1)["strata"]["c"]
        self.assertEqual(counts["payer_history_missing"], 1)
        self.assertEqual(counts["user_history_found"], 1)
        self.assertEqual(counts["unavailable"], 1)

    def test_fail_closed_on_reference_or_balance_disagreement(self):
        tx, _, _ = fixture()
        for args in [(10, "sig", "c"), (9, "other", "a"), (9, "sig", "fail")]:
            with self.assertRaises(ValueError):
                probe.evidence(tx, *args, {"trader"})
        tx["meta"]["postBalances"].pop()
        with self.assertRaises(ValueError):
            probe.evidence(tx, 9, "sig", "a", {"trader"})

    def test_block_receipt_differences_missing_duplicates_and_failures_stay_visible(self):
        tx, _, _ = fixture()
        selected = {"c":{"sig":(9, {"trader"})}, "a":{"other":(9, set())}}
        peer = Mock(peer="test", calls=1)
        peer.block.return_value = dict(blockhash="h", transactions=[tx])
        def compare(direct):
            return probe.compare_blocks(selected, direct, peer)["strata"]
        key = {("c","sig"):probe.receipt_digest(tx)}
        seen = compare(key)
        peer.block.assert_called_once_with(9)
        self.assertEqual(seen["c"]["same_receipt"], 1)
        self.assertEqual(seen["a"]["missing_or_ambiguous_signature"], 1)
        self.assertEqual(compare({})["c"]["only_block_verified"], 1)
        tx["meta"]["postBalances"][0] += 1
        self.assertEqual(compare(key)["c"]["receipt_disagreements"], 1)
        peer.block.return_value["transactions"].append(tx)
        self.assertEqual(compare(key)["c"]["missing_or_ambiguous_signature"], 1)
        peer.block.side_effect = probe.Unavailable("no response")
        self.assertEqual(compare(key)["c"]["block_unavailable"], 1)

    def test_sampling_is_stable_and_keeps_one_signature_per_kind(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "sample.gz"
            rows = [dict(k="a", g=f"sig{i}", s=i, user=u) for i in range(40)
                    for u in ("payer", "trader")]
            def draw(records):
                with gzip.open(f,"wt") as g:
                    for row in records:
                        print(json.dumps(row), file=g)
                return probe.sample([f], 5)
            first = draw(rows)
            self.assertEqual(first, draw(reversed(rows)))
            self.assertEqual(len(first["a"]), 5)
            self.assertTrue(all(u == {"payer", "trader"} for _,u in first["a"].values()))


if __name__ == "__main__":
    unittest.main()
