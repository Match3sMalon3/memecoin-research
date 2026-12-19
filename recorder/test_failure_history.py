"""Offline tests of post-score fee discovery. No connection to a provider."""
from collections import Counter
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
import q000_failure_history as probe


def entry(slot, signature, err=None):
    return dict(slot=slot, signature=signature, err=err, confirmationStatus="finalized")


def failed(signature, err, kinds="ca"):
    return dict(transaction=dict(signatures=[signature], message=dict(accountKeys=["private-payer"])),
                meta=dict(err=err, fee=10, preBalances=[100], postBalances=[90],
                          loadedAddresses=dict(readonly=[probe.PROGRAMS[k] for k in kinds])))


class Fixture:
    def __init__(self):
        self.calls = []
        self.block_rows = [failed("private-missing", "MaxLoadedAccountsDataSizeExceeded"),
                           failed("private-live", {"InstructionError": [2, "Error"]}, "c"),
                           failed("private-recovered", "OtherFailure", "a")]
        self.pages = {}
        for kind, program in probe.PROGRAMS.items():
            self.pages["next-" + kind] = [
                entry(100, tx["transaction"]["signatures"][0], tx["meta"]["err"])
                for tx in self.block_rows if program in tx["meta"]["loadedAddresses"]["readonly"]]
            self.pages["next-" + kind].append(entry(99, "boundary"))
        self.direct = dict(slot=100, **self.block_rows[0])

    def block(self, slot):
        return dict(blockhash="fixture", transactions=self.block_rows)

    def call(self, method, args):
        self.calls.append((method, args))
        if method == "getTransaction":
            return self.direct
        if method != "getSignaturesForAddress":
            raise AssertionError(method)
        if args[1]["before"] not in self.pages:
            raise probe.Unavailable("no response")
        return self.pages[args[1]["before"]]


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.client = Fixture()
        self.live = {100: {("fail", "private-live"): 1, ("c", "same"): 1},
                     102: {("c", "next-c"): 1, ("a", "next-a"): 1, ("c", "z"): 1},
                     110: {("a", "earlier_in_alphabet"): 1}}
        self.recovery = {100: {("fail", "private-recovered"): 1, ("fail", "private-live"): 1}}

    def run_check(self):
        return probe.compare(self.client, {100: [2, 3]}, self.live, self.recovery)

    def test_later_live_anchors_and_deduplicated_failure(self):
        result = self.run_check()
        self.assertTrue(result["complete"])
        self.assertEqual(result["all_failures"]["exact"], 3)
        for k in "ca":
            self.assertEqual(result["all_failures"][k + "_exact"], 2)
        self.assertEqual(result["discovery"]["recovered_known"], 1)
        self.assertEqual(result["confirmed"]["positive_fee_equals_debit"], 1)
        self.assertEqual([args[1]["before"] for _, args in self.client.calls[:2]], ["next-c", "next-a"])
        self.assertEqual([call[0] for call in self.client.calls], ["getSignaturesForAddress"] * 2 +
                         ["getTransaction"])
        self.assertNotIn("private-", json.dumps(result))

    def test_empty_and_out_of_range(self):
        self.assertEqual(probe.compare(self.client, {}, {}, {})["blocks"], 0)
        self.assertEqual(self.client.calls, [])
        self.live = {100: self.live[100], 101: {("fail", "x"): 1}, 117: self.live[102]}
        result = self.run_check()
        self.assertEqual(result["history"]["no_anchor"], 2)
        self.assertFalse(result["complete"])
        self.assertEqual(self.client.calls, [])

    def test_require_verified_day_before_any_network_request(self):
        with patch.object(probe, "verify_archive", side_effect=ValueError("archive changed")), \
                patch.object(probe, "Client") as create:
            with self.assertRaisesRegex(ValueError, "archive changed"):
                probe.audit(Path("."), "20261218")
            create.assert_not_called()

    def test_no_deficits_and_inconsistent_original(self):
        report = dict(per_block={"100": {"fail": [3, 3]}, "101": "unavailable", "102": {}},
                      random={"fail": {"matched": 3, "total": 3}})
        with patch.object(probe, "verify_archive", return_value=({"report_sha256": "a"}, report, {})), \
                patch.object(probe, "sha", return_value="b"), patch.object(probe, "events") as read:
            result = probe.audit(Path("."), "20261218")
            self.assertEqual(result["requests"], 0)
            self.assertEqual(result["blocks"], 0)
            read.assert_not_called()
            report["random"]["fail"]["total"] += 1
            with self.assertRaisesRegex(ValueError, "reconcile"):
                probe.audit(Path("."), "20261218")

    def test_split_slot_must_cross_older_boundary(self):
        entries = self.client.pages["next-c"]
        self.client.pages["next-c"] = entries[:1]
        self.client.pages["private-missing"] = entries[1:]
        result = self.run_check()
        self.assertEqual(result["history"]["pages"], 3)
        self.assertTrue(result["complete"])
        self.client.pages["private-missing"] = entries[1:-1]
        self.client.pages["private-live"] = [entry(100, "not-a-failure")]
        result = self.run_check()
        self.assertEqual(result["all_failures"]["exact"], 3)
        self.assertEqual(result["history"]["page_limit"], 1)
        self.assertFalse(result["complete"])

    def test_unavailable_invalid_and_short_pages_are_unresolved(self):
        del self.client.pages["next-a"]
        for row in (entry(103, "future"), entry(98, "next-c"), entry(99, "private-missing"),
                    entry(True, "bad-slot"), entry(100, "bad-err", {}), {},
                    dict(entry(99, "other"), confirmationStatus="confirmed")):
            self.client.pages["next-c"] = [entry(100, "private-missing", "Error"), row]
            result = self.run_check()
            self.assertEqual(result["history"]["invalid_page"], 1)
            self.assertEqual(result["history"]["unavailable"], 1)
            self.assertEqual(result["all_failures"]["history"], 0)
            self.assertFalse(result["complete"])
        self.client.pages["next-c"] = []
        self.assertEqual(self.run_check()["history"]["short"], 1)

    def test_mismatched_program_or_error_cannot_hide_in_union(self):
        self.client.pages["next-c"].pop(0)
        result = self.run_check()
        self.assertEqual(result["all_failures"]["exact"], 3)
        self.assertFalse(result["complete"])
        self.client.pages["next-c"][:0] = [entry(100, "private-missing", "Different"),
                                           entry(100, "other", "Spurious")]
        result = self.run_check()
        self.assertEqual(result["all_failures"]["changed_error"], 1)
        self.assertEqual(result["all_failures"]["extra"], 1)
        self.assertEqual(result["confirmed"]["targets"], 0)
        self.assertFalse(result["complete"])

    def test_unavailable_reference_and_changed_counts(self):
        with patch.object(self.client, "block", side_effect=probe.Unavailable("offline")):
            result = self.run_check()
            self.assertEqual(result["status"]["reference_unavailable"], 1)
            self.assertFalse(result["complete"])
        self.client.block_rows.pop()
        result = self.run_check()
        self.assertEqual(result["status"]["invalid_or_different_reference"], 1)
        self.assertFalse(result["complete"])

    def test_bad_direct_receipts_and_limit(self):
        for response in (None, dict(self.client.direct, slot=101), dict(slot=100, **failed("other", "Error"))):
            with patch.object(self.client, "direct", response):
                self.assertFalse(self.run_check()["complete"])
        with patch.object(probe, "RECEIPT_LIMIT", 0):
            result = self.run_check()
            self.assertEqual(result["confirmed"]["beyond_limit"], 1)
            self.assertFalse(result["complete"])
        for field, value in (("fee", 0), ("preBalances", [True]), ("postBalances", [95])):
            with patch.dict(self.client.direct["meta"], {field: value}):
                self.assertFalse(self.run_check()["complete"])

    def test_changed_charge_and_invalid_sort(self):
        counts = Counter()
        probe.confirm(self.client, 100, "private-missing",
                      ("MaxLoadedAccountsDataSizeExceeded", "other-payer", 10, 10), counts)
        self.assertEqual(counts["disagreed"], 1)
        self.client.pages["next-c"] = [entry(99, "boundary"), entry(100, "late")]
        self.assertEqual(self.run_check()["history"]["invalid_page"], 1)


if __name__ == "__main__":
    unittest.main()
