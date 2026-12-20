"""Offline tests for Q000-C1 collection, recovery and admission. No market or remote access."""
import calendar
from collections import Counter
from contextlib import redirect_stdout
import fcntl
import gzip
import io
import json
import random
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "recorder"))
sys.path.insert(0, str(ROOT / "validation"))
import canonical
import events
import public_rpc
import pump_recorder as capture
import q000_store as store
import recover_minutes as repair
import q000_daily as daily
import q000_health as health
import q000_summary as summary
import q000_transport as transport
import q000_window_audit as inverse
import validate_blocks as validator

DAY = "20261217"
T = calendar.timegm((2026, 12, 17, 0, 0, 0))


def row(s, kind="fail"):
    fields = {"c": dict(mint="m", buy=False, sol=3, tok=4, user="u"),
              "a": dict(pool="p", buy=False, quote=5, base=6, user="u"),
              "fail": dict(err="failed")}
    return dict(s=s, g=f"sig{s}{kind}", k=kind, **fields[kind])


class FakeRPC:
    peer = "test"

    def __init__(self, broken=None):
        self.broken = broken
        self.fetched = []

    def produced(self, lo, hi):
        return list(range(lo, hi + 1))

    def block(self, slot):
        self.fetched.append(slot)
        if slot == self.broken:
            raise public_rpc.Unavailable("offline")
        return slot


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.out = io.StringIO()
        context = redirect_stdout(self.out)
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        # Fixtures use kilobytes. Run on CI even with <4 GiB free.
        free = patch.object(store.shutil, "disk_usage", return_value=type("Disk", (), {"free": 2**35}))
        free.start()
        self.addCleanup(free.stop)

    def write(self, slots, t=T, kinds=("fail",), truncated=None):
        w = store.Writer(self.folder)
        streams = {k: store.Stream() for k in ("a", "c")}
        for s in slots:
            for kind, stream in streams.items():
                w.observe(s, stream, kind, t)
            for k in kinds:
                w.write(dict(row(s, k), r=t*1000))
            if truncated == s:
                w.write(dict(s=s, g=f"sig{s}", k="trunc", r=t*1000))
        w.close()

    def test_contract(self):
        daily.verify_code()

    def test_venue_fields_round_trip_without_changing_registered_identity(self):
        notifications = store.read(ROOT / "recorder/fixtures/log_samples.json")
        checked = set()
        for msg in notifications:
            value = msg["params"]["result"]["value"]
            for data in capture.parse_logs(value["logs"])[0]:
                original = events.decode(data)
                if not original or original["k"] not in ("a", "c"):
                    continue
                name, fields = events.raw(data)
                extended = capture.event(data)
                self.assertEqual(canonical.identity(dict(extended, g="test")),
                                 canonical.identity(dict(original, g="test")))
                quote = {"TradeEvent":"quote_amount", "BuyEvent":"quote_amount_in",
                         "SellEvent":"quote_amount_out"}[name]
                for key in (quote, "virtual_quote_reserves", "cashback", "buyback_fee"):
                    self.assertEqual(extended[key], fields[key])
                checked.add(name)
        self.assertEqual(checked, {"TradeEvent", "BuyEvent", "SellEvent"})
        self.assertEqual(json.loads(store.dumps({"reserve": -(2**100)})), {"reserve": -(2**100)})

    def test_low_disk_is_a_distinct_stop(self):
        with self.assertRaises(store.LowSpace):
            store.check_space(self.folder, 2**36)

    def test_no_recovery_or_checkpoint_below_reserve(self):
        self.write([1, 2, 3])
        with patch.object(store.shutil, "disk_usage", return_value=type("Disk", (), {"free": 1})):
            with self.assertRaises(store.LowSpace):
                repair.process(self.folder, FakeRPC())
        self.assertFalse((self.folder / "backfill").exists())

    def test_daily_and_recovery_timer_collision_preserves_cursor(self):
        self.write([1, 2, 3])
        with (self.folder / "recovery.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with patch.object(repair, "Client", side_effect=AssertionError):
                self.assertIsNone(repair.run(self.folder))
        self.assertFalse((self.folder / "backfill").exists())
        self.assertIn("in progress", self.out.getvalue())
        with patch.object(repair, "block_rows", lambda s, _: [row(s)]):
            result = repair.process(self.folder, FakeRPC())
        self.assertEqual(result["high"], 3)
        self.assertEqual(result["minutes"], 1)

    def test_stream_never_credits_open_ends_or_jumps(self):
        stream = store.Stream()
        self.assertEqual([stream.observe(s) for s in [1, 1, 2, 3, 6, 7, 8]],
                         [None, None, None, 2, None, None, 7])
        self.assertIsNone(store.Stream().observe(9))

    def test_witnesses_are_per_program_and_truncation_overrides(self):
        indexes = [dict(c=[1, 2, 3], a=[2, 3, 4], trunc=[3])]
        self.assertEqual(repair.candidates([1, 2, 3, 4], indexes), [1, 3, 4])

    def test_missing_result_does_not_turn_into_a_valid_frame(self):
        w = store.Writer(self.folder)
        sh = capture.Shared(w)
        with self.assertRaises(capture.FeedError):
            sh.handle(b'{"params":{"error":{}}}', T, "a", "a", store.Stream())
        self.assertFalse(sh.seen)
        w.close()

    def test_duplicate_notices_and_replay_after_restart(self):
        now = time.time()
        for _ in range(2):
            w = store.Writer(self.folder)
            sh = capture.Shared(w)
            streams = {k: store.Stream() for k in ("a", "c")}
            for s in [1, 2, 3]:
                message = store.dumps({"params": {"result": {"context": {"slot": s},
                    "value": {"signature": f"tx{s}", "err": "fail", "logs": []}}}})
                for k in streams:
                    sh.handle(message, now, k, k, streams[k])
            w.close()
        meta = store.read(next((self.folder / "index").glob("*.json")))
        self.assertEqual(meta["counts"], {"fail": 3})
        self.assertEqual(meta["a"], [2])
        self.assertEqual(meta["c"], [2])
        self.assertEqual(len(list(validator.rows(next(self.folder.glob("*.gz"))))), 3)

    def test_partial_member_is_preserved_and_next_minute_readable(self):
        w = store.Writer(self.folder)
        w.close()
        f = self.folder / "rec3_20261217_0000.jsonl.gz.part"
        f.write_bytes(b"incomplete")
        self.write([100], T+60)
        self.assertEqual(next((self.folder/"interrupted").iterdir()).read_bytes(), b"incomplete")
        self.assertEqual(list(validator.rows(next(self.folder.glob("*.gz"))))[0]["s"], 100)

    def test_does_not_move_legacy_recording(self):
        f = self.folder / "rec3_20261217_0000.jsonl.gz"
        f.write_bytes(b"legacy")
        with self.assertRaises(RuntimeError):
            store.Writer(self.folder)
        self.assertEqual(f.read_bytes(), b"legacy")

    def test_multiset_difference_preserves_repeated_trades(self):
        item = row(3, "a")
        have = Counter([canonical.identity(item)])
        recovered = list(canonical.missing([item, item], have))
        self.assertEqual(recovered, [dict(item, src="B", live=False)])

    def test_coverage_alone_does_not_detect_an_extra_copy_or_a_changed_fee(self):
        trade = dict(row(3, "c"), fee=10)
        live = Counter([canonical.identity(trade)] * 2)
        details = Counter([inverse.exact(dict(trade, fee=11))] * 2)
        stats = inverse.measure([trade], live, Counter(), details, False)
        self.assertEqual(stats["matched"], {"c":1})
        self.assertEqual(stats["still_missing"], {})
        self.assertEqual(stats["extra"], {"c":1})
        self.assertEqual(stats["payload_disagreements"], {"c":1})

    def test_partial_slot_receives_exactly_one_recovery_credit(self):
        trade = row(3,"a")
        failed = row(3)
        live = Counter([canonical.identity(trade)])
        recovered = Counter([canonical.identity(failed)])
        details = Counter([inverse.exact(dict(trade, r=1, n=0)), inverse.exact(
            dict(failed, src="B", pos=41, live=False))])
        stats = inverse.measure([trade, failed], live, recovered, details, False)
        self.assertEqual(stats["missing_live_without_empty_or_truncation"], {"fail":1})
        self.assertEqual(stats["added_matches"], {"fail":1})
        self.assertEqual(stats["extra"], {})
        self.assertEqual(stats["payload_disagreements"], {})

    def test_signed_clock_buckets_cover_every_reference_event_once(self):
        trade = row(3, "c")
        key = canonical.identity(trade)
        times = [1000*T + d for d in (-1, 0, 5000, 5001, 15000, 15001, 60000, 60001)]
        result = inverse.availability([trade]*10, {key: times}, {key: 1}, T)
        self.assertEqual(result, {"c": {"before_block_clock":1, "zero_to_5s":2, "over_5_to_15s":2,
                                       "over_15_to_60s":2, "over_60s":1, "recovery_only":1, "missing":1}})
        self.assertEqual(sum(result["c"].values()), 10)

    def test_timing_uses_first_matching_observations_and_excludes_excess(self):
        trade = row(3, "a")
        key = canonical.identity(trade)
        failed = row(3)
        fk = canonical.identity(failed)
        receipts = {key: [T*1000 + 60_001, T*1000, None], fk: [False, None]}
        result = inverse.availability([trade, failed, failed, failed], receipts, {key:5, fk:2}, T)
        self.assertEqual(result, {"a":{"zero_to_5s":1}, "fail":{"no_receipt_time":2,"recovery_only":1}})
        self.assertEqual(inverse.availability([trade], receipts, {}, None), {"a":{"no_block_time":1}})
        self.assertEqual(inverse.availability([trade], {}, {key:8}, T), {"a":{"recovery_only":1}})
        self.assertEqual(inverse.availability([dict(k="new")], {}, {}, T), {})

    def test_timing_keeps_same_signature_in_different_slots_separate(self):
        path = self.folder / "minutes.gz"
        trade = row(3, "c")
        key = canonical.identity(trade)
        with gzip.open(path, "wt") as f:
            for item in (dict(trade, r=T*1000), dict(trade, s=4, r=T*1000+8000),
                         dict(trade, s=5, r=T*1000+9000), dict(k="trunc", s=4)):
                f.write(json.dumps(item)+"\n")
        times = {}
        _, _, truncated = inverse.events([path], {3,4}, times)
        self.assertEqual(truncated, {4})
        self.assertEqual(times, {3:{key:[T*1000]}, 4:{key:[T*1000+8000]}})

    def test_visibility_compares_identities_even_when_the_total_is_right(self):
        first = row(8, "c")
        other = dict(first, g="other")
        stamps = {canonical.identity(first): [1000*T, 1000*T],
                  canonical.identity(dict(other, g="substitute")): [1000*T + 50]}
        result = inverse.visibility([first, first, other], stamps, T)
        early = result["receipt_5s"]
        self.assertEqual(result["summary"]["timed_multiple_groups"], 1)
        self.assertEqual((early["matched_trades"], early["missing_trades"], early["extra_trades"]), (2,1,1))
        self.assertEqual((early["both"], early["equal_count_different_events"], early["exact"]), (1,1,0))
        self.assertEqual(result["minute_5s"]["missing_trades"], 3)
        self.assertEqual(result["minute_60s"], early)
        self.assertNotIn("substitute", json.dumps(result))

    def test_visibility_distinguishes_minute_boundaries_and_preserves_late_excess(self):
        trade = row(1, "a")
        k = canonical.identity(trade)
        # The last millisecond of a minute is visible at the boundary.
        # A receipt exactly on it must wait for the following minute.
        result = inverse.visibility([trade], {k:[T*1000+59_999, T*1000+60_000]}, T+55)
        self.assertEqual(result["minute_5s"]["exact"], 1)
        self.assertEqual(result["receipt_5s"]["extra_only"], 1)
        self.assertEqual(result["minute_60s"]["extra_trades"], 0)
        result = inverse.visibility([trade], {k:[T*1000+5000, T*1000+5001]}, T)
        self.assertEqual(result["receipt_5s"]["exact"], 1)
        self.assertEqual(result["receipt_15s"]["extra_only"], 1)
        self.assertEqual(result["minute_60s"]["extra_only"], 1)

    def test_visibility_separates_live_only_markets_venues_and_untimed_repairs(self):
        curve = row(1, "c")
        swap = dict(row(1, "a"), pool=curve["mint"])
        # The second curve event came only from repair. A different
        # pool was observed live without a corresponding finalized trade.
        receipts = {canonical.identity(r):[1000*T] for r in (curve, swap, dict(swap, pool="orphan"))}
        result = inverse.visibility([curve, curve, swap, row(1)], receipts, T)
        summary = result["summary"]
        self.assertEqual((summary["reference_groups"], summary["live_only_groups"]), (2,1))
        self.assertEqual((summary["reference_trades"], summary["timed_multiple_groups"]), (3,1))
        first = result["receipt_60s"]
        self.assertEqual((first["exact"], first["missing_only"], first["exact_multiple_groups"]), (1,1,0))
        self.assertEqual((first["visible_live_only_groups"], first["extra_trades"]), (1,1))
        self.assertEqual(result["minute_5s"]["visible_live_only_groups"], 0)
        self.assertEqual(inverse.visibility([curve], {}, T)["receipt_60s"]["missing_only"], 1)

    def test_visibility_excludes_entire_market_for_inconsistent_clocks(self):
        trade = row(1, "a")
        k = canonical.identity(trade)
        for stamp, block, reason in [(None,T,"invalid_receipt"), (True,T,"invalid_receipt"),
                                     (1000*T-1,T,"before_block_clock"), (1000*T,None,"no_block_time")]:
            result = inverse.visibility([trade], {k:[1000*T, stamp]}, block)
            self.assertEqual(set(result), {"summary"})
            summary = result["summary"]
            self.assertEqual(summary[reason], 1)
            self.assertEqual((summary["excluded_reference_groups"], summary["excluded_reference_trades"]), (1,1))
        result = inverse.visibility([], {k:[0]}, T)
        self.assertEqual(result["summary"]["excluded_live_only_groups"], 1)

    def test_visibility_reconciles_per_trade_timing_buckets_with_multiplicity(self):
        rng = random.Random(109)
        for _ in range(20):
            block = T + rng.randrange(60)
            rows, receipts = [], {}
            for j in range(15):
                trade = dict(row(7, rng.choice(("c", "a"))), g=str(j))
                rows.extend([trade] * rng.randrange(4))
                stamps = [block * 1000 + rng.randrange(70000) for _ in range(rng.randrange(4))]
                if stamps:
                    receipts[canonical.identity(trade)] = stamps
            totals = inverse.availability(rows, receipts, {}, block)
            views = inverse.visibility(rows, receipts, block)
            count = 0
            for sec, bucket in [(5,"zero_to_5s"), (15,"over_5_to_15s"), (60,"over_15_to_60s")]:
                count += sum(x[bucket] for x in totals.values())
                self.assertEqual(views[f"receipt_{sec}s"]["matched_trades"], count)
                for policy in ("receipt", "minute"):
                    result = views[f"{policy}_{sec}s"]
                    visible = sum((t if policy == "receipt" else (t//60000+1)*60000) <= (block+sec)*1000
                                  for stamps in receipts.values() for t in stamps)
                    self.assertEqual(result["matched_trades"] + result["extra_trades"], visible)
                    self.assertEqual(result["matched_trades"] + result["missing_trades"], len(rows))
                    self.assertEqual(sum(result[k] for k in ("both", "missing_only", "extra_only", "exact")),
                                     views["summary"]["reference_groups"])

    def test_post_score_visibility_uses_live_time_only_and_counts_each_block(self):
        self.write([1, 2], T, kinds=("a",))
        live = list(self.folder.glob("*.gz"))
        recovery = self.folder / "repair.gz"
        with gzip.open(recovery, "wt") as out:
            out.write(json.dumps(dict(row(2, "a"), src="B", live=False, pos=0)) + "\n")
        client = FakeRPC()
        client.calls, client.wire_bytes = 0, 0
        client.block = lambda s: dict(blockTime=T, transactions=[dict(transaction=dict(signatures=[f"sig{s}a"]))])
        def decoded(s, *args):
            return [dict(row(s, "a"), pos=0)] * s
        report = dict(per_block={"1":{"a":[1,1]}, "2":{"a":[2,2]}})
        with patch.object(canonical, "block_rows", side_effect=decoded):
            check = inverse.compare(report, client, {}, live, [recovery])
        views = check["visibility"]
        self.assertEqual(check["counts"]["matched"], {"a":3})
        self.assertEqual(views["summary"]["reference_groups"], 2)
        self.assertEqual(views["receipt_5s"]["matched_trades"], 2)
        self.assertEqual(views["minute_5s"]["missing_trades"], 3)
        self.assertEqual(views["minute_60s"]["exact"], 1)
        self.assertEqual(views["minute_60s"]["missing_only"], 1)

    def test_in_block_order_separates_ties_from_inversions_and_untimed_pairs(self):
        rows = [dict(row(8, "a"), pos=i, g=f"s{i}") for i in (7,3,4,8)]
        # Ledger positions 3,4,7,8 have receipt times 102,101,102,unknown.
        receipts = {canonical.identity(r): [t] for r,t in zip(rows,[102,102,101,None])}
        result = inverse.receipt_order(rows, receipts)
        self.assertEqual(result, {"a":{"pairs":6,"groups":1,"untimed":3,"ordered":1,"inverted":1,"tied":1}})
        self.assertEqual(inverse.receipt_order(rows[::-1], receipts), result)

    def test_order_collapses_repeated_events_and_scopes_each_market_to_its_slot(self):
        first = dict(row(1, "c"), pos=3)
        second = dict(first, pos=5, g="later")
        same_tx = dict(first, tok=200)
        # Different mint, slot or venue must never add a pair to this curve.
        rows = [first, first, same_tx, second, dict(first, mint="other", pos=4),
                dict(second, s=2, pos=9), dict(row(1, "a"),pos=6), row(1)]
        receipts = {canonical.identity(first): [23, 25], canonical.identity(same_tx): [15],
                    canonical.identity(second): [20]}
        self.assertEqual(inverse.receipt_order(rows,receipts), {"c":{"pairs":1,"groups":1,"ordered":1}})
        self.assertEqual(inverse.receipt_order(rows,{}), {"c":{"pairs":1,"groups":1,"untimed":1}})

    def test_fee_and_invocation_evidence_are_separate(self):
        keys = ["payer", "router", events.PUMP]
        router = dict(instructions=[dict(programIdIndex=1)])
        venue = dict(instructions=[dict(programIdIndex=2)])
        meta = dict(err="failed", fee=5000, preBalances=[8000,1,1], postBalances=[3000,1,1],
                    innerInstructions=[], logMessages=["Program log: Program "+events.PUMP+" invoke [2]"])
        tests = [(router, meta, "account_reference_only"), (venue, meta, "planned_only"),
                 (router, dict(meta,innerInstructions=[venue]), "invocation_evidence"),
                 (venue, dict(meta,logMessages=[f"Program {events.PUMP} invoke [1]"]), "invocation_evidence")]
        for msg, status, group in tests:
            found = inverse.failure_evidence(keys,msg,status)
            self.assertEqual(found, {"failures":1, "fee_known":1, "fee_nonzero":1, "payer_checked":1,
                                     "payer_debit_equals_network_fee":1, group:1})

    def test_missing_or_malformed_failure_fields_stay_unknown(self):
        keys = ["payer", events.AMM]
        for extra in (dict(logMessages=None),dict(logMessages=["Log truncated"]),
                      dict(logMessages=[None]),dict(innerInstructions=None),dict(innerInstructions=[{}]),
                      dict(innerInstructions=[dict(instructions=[dict(programIdIndex=-1)])])):
            status = dict(dict(logMessages=[],innerInstructions=[]), **extra)
            found = inverse.failure_evidence(keys,dict(instructions=[]),status)
            self.assertEqual(found, {"failures":1,"indeterminate":1})
        bad = inverse.failure_evidence(keys,dict(instructions=[dict(programIdIndex=True)]),
                                      dict(fee=False,innerInstructions=[],logMessages=[]))
        self.assertEqual(bad, {"failures":1,"indeterminate":1})
        mismatch = inverse.failure_evidence(keys,{},dict(fee=5000,preBalances=[6000,1],postBalances=[999,1]))
        self.assertEqual(mismatch["payer_checked"],1)
        self.assertNotIn("payer_debit_equals_network_fee", mismatch)

    def test_failed_receipts_use_loaded_program_and_actual_position(self):
        tx = dict(transaction=dict(message=dict(accountKeys=["payer","router"],instructions=[])),
                  meta=dict(err="failed",innerInstructions=[dict(instructions=[dict(programIdIndex=2)])],
                            loadedAddresses=dict(writable=[],readonly=[events.AMM]),logMessages=None))
        counts = inverse.failed_transactions([dict(k="c",pos=0), dict(k="fail",pos=1)], [{},tx])
        self.assertEqual(counts,{"failures":1,"invocation_evidence":1})
        self.assertNotIn(events.AMM, json.dumps(counts))

    def test_fee_only_failures_can_be_recovered_or_absent_even_with_other_live_rows(self):
        meta = dict(err="MaxLoadedAccountsDataSizeExceeded", logMessages=None, innerInstructions=None,
                    computeUnitsConsumed=0, fee=7, preBalances=[10, 5], postBalances=[3, 5])
        def transaction(i, **changes):
            return dict(transaction=dict(signatures=[str(i)], message=dict(accountKeys=["payer",events.PUMP])),
                        meta=dict(meta, **changes))
        txs = [transaction(0, err={"InstructionError":[0,"failure"]}, logMessages=["log"]),
               transaction(1), transaction(2), transaction(3, postBalances=[10,5])]
        rows = list(canonical.block_rows(2, dict(blockhash="x", transactions=txs)))
        live = Counter({("fail","0"):1})
        repaired = Counter({("fail","0"):1, ("fail","1"):1})
        groups = inverse.failure_delivery(rows,txs,live,repaired)
        self.assertEqual(groups["live"], {"failures":1})
        self.assertEqual(groups["recovery_only"], dict(failures=1, logs_null=1, account_data_limit=1,
                         limit_no_execution_details=1, limit_no_execution_debit_verified=1))
        self.assertEqual(groups["missing"], dict(failures=2, logs_null=2, account_data_limit=2,
                         limit_no_execution_details=2, limit_no_execution_debit_verified=1))
        self.assertNotIn("payer", json.dumps(groups))

    def test_missing_fields_and_false_are_not_evidence_of_zero_compute(self):
        meta = dict(err="MaxLoadedAccountsDataSizeExceeded",logMessages=None,innerInstructions=None,
                    computeUnitsConsumed=0)
        cases = [dict(meta, computeUnitsConsumed=False),dict(meta, logMessages=[]),dict(meta,innerInstructions=[])]
        cases += [{k:v for k,v in meta.items() if k!=excluded}
                  for excluded in ("logMessages","innerInstructions","computeUnitsConsumed")]
        for status in cases:
            result = inverse.failure_delivery([dict(k="fail",pos=0,g="x")],[dict(meta=status)],{},{})
            self.assertEqual(result["missing"]["account_data_limit"],1)
            self.assertNotIn("limit_no_execution_details",result["missing"])
            self.assertEqual(result["missing"]["logs_unspecified"],int("logMessages" not in status))

    def test_window_diagnostic_refuses_daily_data_and_fresh_draws(self):
        rep = dict(label=DAY, window=[T,T+86400], per_block={}, tool=validator.VERSION)
        with self.assertRaisesRegex(ValueError, "test window"):
            inverse.audit(self.folder,rep,FakeRPC())
        with self.assertRaisesRegex(ValueError, "test window"):
            inverse.audit(self.folder,dict(rep,label=f"window_{T}_{T+86400}"),FakeRPC())

    def test_excess_rows_are_distinguished_by_signature_and_source(self):
        good = canonical.identity(row(3, "a"))
        altered = canonical.identity(dict(row(3, "a"), quote=4))
        missing = canonical.identity(row(3))
        live = Counter({good: 2, altered: 1, missing: 1})
        stats = inverse.measure([row(3, "a")], live, Counter({missing: 2}), Counter(),
                                False, {good[1]})
        self.assertEqual(stats["extra"], {"a": 2, "fail": 3})
        self.assertEqual(stats["duplicate_identity"], {"a": 1})
        self.assertEqual(stats["different_event"], {"a": 1})
        self.assertEqual(stats["absent_live_signature"], {"fail": 1})
        self.assertEqual(stats["absent_recovered_signature"], {"fail": 2})

    def test_draw_uses_only_archived_members_and_authenticated_bounds(self):
        self.write([1, 2, 3], T, validator.KINDS)
        self.write([5, 6], T+3600)
        self.write([10, 11], T+86340, validator.KINDS)
        self.write([12], T+86400)
        store.atomic(self.folder/"layout.json",dict(started=T-1,layout="q000-minute-v1"))
        snap = daily.freeze_inputs(self.folder,DAY,T+90000)
        info, members = store.read(snap/"intake.json"), store.read(snap/"members.json")
        self.write([8], T+7200)
        (self.folder/"backfill").mkdir(exist_ok=True)
        (self.folder/"backfill/bf3_late.jsonl.gz").write_bytes(b"late batch")
        live, recovered = inverse.archived_files(self.folder, info, members, [3, 10])
        self.assertEqual([p.name[5:18] for p in live],
                         [DAY+"_0000", DAY+"_2359", "20261218_0000"])
        self.assertEqual(recovered, [])
        path = self.folder/"index"/(DAY+"_0100.json")
        store.atomic(path, dict(store.read(path), hi=10))
        with self.assertRaisesRegex(ValueError, "indexes changed"):
            inverse.archived_files(self.folder, info, members, [3, 10])

    def test_post_score_audit_checks_exact_slots_and_rejects_unusable_peer_data(self):
        self.write([1, 2, 3, 4], T)
        client = FakeRPC()
        client.calls, client.wire_bytes = 0, 0
        def block(s):
            client.fetched.append(s)
            if s == 2:
                raise public_rpc.Unavailable("offline")
            tx = dict(transaction=dict(signatures=["sig1fail"],
                                       message=dict(accountKeys=[events.PUMP])),
                      meta=dict(err="failed"))
            return dict(blockhash="x", transactions=[tx, tx] if s == 4 else [tx])
        client.block = block
        per = {"1": {"fail":[1,1]}, "2": {}, "3": {"fail":[1,1]}, "4": {}, "5": "error"}
        result = inverse.compare(dict(per_block=per), client, {}, list(self.folder.glob("*.gz")), [])
        self.assertEqual(client.fetched, [1, 2, 3, 4])
        self.assertEqual(result["blocks"]["checked"], 2)
        self.assertEqual(result["blocks"]["reference_unavailable"], 1)
        self.assertEqual(result["blocks"]["second_read_unavailable"], 2)
        self.assertEqual(result["blocks"]["reference_disagreement"], 1)
        self.assertEqual(result["differences"], {"fail":{"fewer_same_slot_matches":1}})
        self.assertEqual(result["counts"]["matched"], {"fail":1})
        self.assertEqual(result["counts"]["absent_live_signature"], {"fail":1})
        self.assertEqual(result["availability"], {"fail":{"no_block_time":1, "missing":1}})
        self.assertEqual(result["failed"], {"failures":2, "indeterminate":2})
        self.assertEqual(result["failure_delivery"],
                         {k:dict(failures=1, logs_unspecified=1) for k in ("live","missing")})
        self.assertNotIn("sig1fail", json.dumps(result))

    def test_original_pool_can_credit_another_slot_but_the_post_score_check_cannot(self):
        self.write([2], T)
        paths = list(self.folder.glob("*.gz"))
        # A signature was first seen in a reconnect slot but finalized
        # in the random slot. Reproduce the unmodified reader's pooling.
        pooled = validator.recorded(str(self.folder), paths, {2, 3})
        finalized = dict(row(2), s=3)
        with patch.object(validator.B, "block_rows", return_value=("ok", T, [finalized])):
            original = validator.compare([3], pooled)
        self.assertEqual(original[3]["fail"], (1, 1))
        report = dict(per_block={"3": original[3]})
        client = FakeRPC()
        client.calls, client.wire_bytes = 0, 0
        tx = dict(transaction=dict(signatures=[finalized["g"]],
                                   message=dict(accountKeys=[events.PUMP])), meta=dict(err="failed"))
        client.block = lambda s: dict(blockhash="x", transactions=[tx])
        checked = inverse.compare(report, client, {}, paths, [])
        self.assertEqual(checked["blocks"]["reference_disagreement"], 1)
        self.assertEqual(checked["differences"], {"fail":{"fewer_same_slot_matches":1}})
        self.assertEqual(checked["availability"]["fail"], {"missing":1})
        self.assertEqual(report["per_block"]["3"]["fail"], (1, 1))

    def test_changed_totals_are_separate_from_changed_credit_in_same_block(self):
        self.write([2], T)
        client = FakeRPC()
        client.calls, client.wire_bytes = 0, 0
        tx = dict(transaction=dict(signatures=["sig2fail"],
                                   message=dict(accountKeys=[events.PUMP])), meta=dict(err="failed"))
        client.block = lambda s: dict(blockhash="x", transactions=[tx])
        report = dict(per_block={"2":{"fail":[0, 1], "a":[1, 1], "c":[1, 3]}})
        checked = inverse.compare(report, client, {}, list(self.folder.glob("*.gz")), [])
        self.assertEqual(checked["blocks"]["reference_disagreement"], 1)
        self.assertEqual(checked["differences"], {"fail":{"more_same_slot_matches":1},
                                                  "a":{"changed_total_blocks":1},
                                                  "c":{"changed_total_blocks":1}})

    def test_post_score_audit_refuses_unverified_or_same_provider_reports(self):
        with self.assertRaises(FileNotFoundError):
            inverse.audit_day(self.folder, DAY)
        peer = "solana-rpc.publicnode.com"
        for reader in [peer, None, "unknown.invalid"]:
            info = dict(reader=reader, frame=dict(peer=peer))
            with patch.object(inverse, "verify_archive", return_value=(info, {}, {})):
                with self.assertRaisesRegex(ValueError, "independent"):
                    inverse.audit_day(self.folder, DAY)

    def test_nontrade_identity_ignores_transport_fields(self):
        event = dict(k="pool", s=2, g="tx", bmint="mint", pool="pool")
        self.assertEqual(canonical.identity(dict(event, r=50)),
                         canonical.identity(dict(event, pos=11, src="B")))

    def test_independent_failed_transaction_lookup_table(self):
        tx = {"transaction": {"message": {"accountKeys": ["payer"]}, "signatures": ["tx"]},
              "meta": {"loadedAddresses": {"readonly": [events.PUMP]}, "err": "failed"}}
        block = {"transactions": [tx], "blockhash": "h"}
        self.assertEqual(list(canonical.block_rows(7, block)),
                         [dict(s=7, g="tx", k="fail", pos=0, p="c", err="failed")])
        tx["meta"] = None
        with self.assertRaises(public_rpc.Unavailable):
            list(canonical.block_rows(7, block))

    def test_missing_program_and_crash_recovery(self):
        self.write([10, 11, 12, 13], truncated=11)
        client = FakeRPC(broken=11)
        def from_block(s, _):
            return [row(s), row(s, "a")]
        with patch.object(repair, "block_rows", from_block):
            with self.assertRaises(public_rpc.Unavailable):
                repair.process(self.folder, client)
            bf = self.folder / "backfill"
            self.assertFalse(list(bf.glob("bf3_*.gz")))
            self.assertFalse((bf / "progress.json").exists())
            client.broken = None
            result = repair.process(self.folder, client)
            self.assertEqual(result["added"], {"a": 3})  # first, truncated and last
            self.assertEqual(result["checked"], 3)
            (bf / "progress.json").unlink()  # crash after batch checkpoint
            previous = len(client.fetched)
            again = repair.process(self.folder, client)
            self.assertEqual(len(client.fetched), previous)
            self.assertEqual(again["added"], {"a": 3})
            self.assertEqual(len(list(bf.glob("bf3_*.gz"))), 1)
            files = validator.files_for(str(self.folder), T, T+60)
            have = validator.recorded(str(self.folder), files, {10, 11, 12, 13})
            self.assertEqual(sum(have.values()), 7)

    def test_late_arrivals_not_written_twice(self):
        self.write([1, 2, 3], truncated=2)
        self.write([2], T+60, ("a",))
        with patch.object(repair, "block_rows", lambda s, _: [row(s), row(s, "a")]):
            result = repair.process(self.folder, FakeRPC(), now=T+1300)
        self.assertEqual(result["added"], {"a": 2})

    def test_gap_between_minutes_and_settle_delay(self):
        self.write([1, 2, 3])
        self.write([7, 8, 9], T+180)
        client = FakeRPC()
        with patch.object(repair, "block_rows", lambda s, _: [row(s)]):
            first = repair.process(self.folder, client, now=T+1260)
            self.assertEqual(first["high"], 3)
            second = repair.process(self.folder, client, now=T+1800)
            self.assertEqual(second["high"], 9)
            self.assertEqual(second["added"], {"fail": 3})
            self.assertTrue({4, 5, 6} <= set(client.fetched))

    def test_recovery_rejects_changed_minute(self):
        self.write([1, 2, 3])
        next(self.folder.glob("*.gz")).write_bytes(b"tampered")
        with self.assertRaises(OSError):
            repair.process(self.folder, FakeRPC())

    def test_no_write_rpc(self):
        with self.assertRaises(ValueError):
            public_rpc.Client().call("sendTransaction", [])

    def test_partial_day_reproduces_original_false_pass_but_is_not_admitted(self):
        store.atomic(self.folder / "layout.json", {"layout": "q000-minute-v1", "started": T-60})
        with gzip.open(self.folder / "rec3_20261217_1200.jsonl.gz", "wb") as f:
            for i in range(300):
                for kind in validator.KINDS:
                    f.write(store.dumps(dict(row(i+1, kind), r=(T+43200)*1000+200*i)) + b"\n")
        with patch.object(validator.B, "produced", lambda a,b: list(range(a,b+1))), \
             patch.object(validator.B, "block_rows",
                          lambda s: ("ok", 0, [row(s,k) for k in validator.KINDS])):
            result = validator.run(str(self.folder), T, T+86400, DAY, 300, 60, 0.99, 300)
        self.assertTrue(result["passed"])
        self.assertEqual(summary.summary(str(self.folder))["consecutive_passing_days"], 1)
        self.assertFalse(daily.intake(self.folder, DAY, T+90000)["eligible"])
        with self.assertRaisesRegex(ValueError, "without its intake"):
            daily.daily(self.folder, DAY, T+90000)

    def test_a_partial_start_is_a_gap_and_idempotent(self):
        store.atomic(self.folder / "layout.json", {"layout": "q000-minute-v1", "started": T+1})
        for _ in range(2):
            daily.daily(self.folder, DAY, T+90000)
        self.assertFalse((self.folder / "validation" / f"{DAY}.json").exists())
        status = store.read(self.folder / "q000_status.json")
        self.assertEqual(status["current_consecutive_days"], 0)

    def test_second_endpoint_must_agree_on_slots_and_edges(self):
        client = FakeRPC()
        slots = list(range(1, 410))
        selected = sorted(random.Random(DAY+"-random").sample(slots, 300))
        rep = dict(slot_range=[1,409], per_block={str(s): {} for s in selected},
                   produced_slots=len(slots), label=DAY, window=[T,T+86400])
        client.call = lambda m,p: T if p[0] == 1 else T+86398
        report = daily.corroborate_frame(rep, client)
        self.assertEqual(report["checked_produced_slots"], len(slots))
        client.call = lambda m,p: T+60
        with self.assertRaisesRegex(ValueError, "minute"):
            daily.corroborate_frame(rep, client)
        rep["per_block"].pop(str(selected[0]))
        with self.assertRaisesRegex(ValueError, "frame"):
            daily.corroborate_frame(rep, client)

    def test_recovery_hash_verification(self):
        bf = self.folder/"backfill"
        (bf/"batches").mkdir(parents=True)
        f = bf/"bf3_test.jsonl.gz"
        f.write_bytes(b"rows")
        with self.assertRaisesRegex(ValueError, "uncommitted"):
            daily.recovery_manifest(self.folder)
        store.atomic(bf/"batches/bf3_test.json", dict(file=f.name, sha256=store.sha(f)))
        self.assertEqual(len(daily.recovery_manifest(self.folder)), 64)
        f.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "bad recovered"):
            daily.recovery_manifest(self.folder)

    def test_archived_recovery_needs_every_original_receipt_and_only_its_own_files(self):
        bf = self.folder/"backfill"
        receipts = bf/"batches"
        receipts.mkdir(parents=True)
        empty = receipts/"bf3_01.json"
        store.atomic(empty, dict(file=None, slots=[10]))
        f = bf/"bf3_02.jsonl.gz"
        f.write_bytes(b"recorded")
        store.atomic(receipts/"bf3_02.json", dict(file=f.name, sha256=store.sha(f)))
        members = {"rec3_day.jsonl.gz": "live"}
        info = dict(recovery_manifest_sha256=daily.recovery_manifest(self.folder, members))
        store.atomic(receipts/"bf3_03.json", dict(file=None, slots=[25]))
        daily.check_recovery_history(self.folder, info, members)
        with self.assertRaisesRegex(ValueError, "inventory"):
            daily.check_recovery_history(self.folder, info, {})
        with self.assertRaisesRegex(ValueError, "inventory"):
            daily.check_recovery_history(self.folder, info, {**members, "backfill/unrelated": "extra"})
        original = empty.read_bytes()
        store.atomic(empty, dict(file=None, slots=[11]))
        with self.assertRaisesRegex(ValueError, "receipts"):
            daily.check_recovery_history(self.folder, info, members)
        empty.unlink()
        with self.assertRaisesRegex(ValueError, "receipts"):
            daily.check_recovery_history(self.folder, info, members)
        empty.write_bytes(original)
        f.write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "bad recovered"):
            daily.check_recovery_history(self.folder, info, members)

    def test_no_recovery_at_intake_stays_empty_after_later_batches(self):
        info = dict(recovery_manifest_sha256=daily.recovery_manifest(self.folder))
        store.atomic(self.folder/"backfill/batches/bf3_01.json", dict(file=None, slots=[2]))
        daily.check_recovery_history(self.folder, info, {})
        with self.assertRaisesRegex(ValueError, "digest"):
            daily.check_recovery_history(self.folder, dict(recovery_manifest_sha256=None), {})

    def test_full_day_frame_requests_do_not_skip_or_duplicate_boundaries(self):
        client = FakeRPC()
        slots = list(range(109, 105700))
        rng = random.Random(DAY + "-random")
        rep = dict(slot_range=[slots[0], slots[-1]], label=DAY, window=[T, T+86400],
                   per_block={str(s): {} for s in rng.sample(slots, 300)}, produced_slots=len(slots))
        client.call = lambda m,p: T if p[0] == slots[0] else T + 86399
        with patch.object(client, "produced", wraps=client.produced) as produced:
            evidence = daily.corroborate_frame(rep, client)
        self.assertEqual(evidence["checked_produced_slots"], len(slots))
        self.assertEqual(produced.call_count, 22)
        self.assertTrue(all(hi-lo < 5000 for (lo,hi), _ in produced.call_args_list))
        self.assertEqual(evidence["page_slots"], 5000)

    def test_reader_is_pinned_before_rpc_and_never_chosen_by_a_score(self):
        self.write([1],T,validator.KINDS)
        self.write([1000],T+86340,validator.KINDS)
        store.atomic(self.folder/"layout.json",dict(started=T-1,layout="q000-minute-v1"))
        snapshot = self.folder/"daily_inputs"/DAY
        with patch.object(daily.subprocess, "run", side_effect=RuntimeError("interrupted")) as command:
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                daily.daily(self.folder,DAY,T+90000)
        self.assertEqual(command.call_args.kwargs["env"]["SOLANA_RPC_HTTP"], public_rpc.DEFAULT)
        self.assertEqual(command.call_args.args[0][2:], [str(snapshot), "--day", DAY])
        self.assertEqual(store.read(snapshot/"reader.json"), {"endpoint": public_rpc.DEFAULT})
        self.assertEqual(daily.validation_endpoint(snapshot, scored=True), public_rpc.DEFAULT)
        self.assertFalse((self.folder/"validation"/f"{DAY}.json").exists())
        store.atomic(snapshot/"reader.json", {"endpoint":"https://other.invalid"})
        with self.assertRaisesRegex(ValueError, "unexpected validation endpoint"):
            daily.daily(self.folder,DAY,T+90010)

    def test_preserved_range_is_complete_ordered_bound_to_day_and_inventory(self):
        info = dict(day=DAY, window=[T, T+86400], inventory_sha256="digest")
        frame = dict(day=DAY, start=2, end=8, slots=[2, 3, 7, 8],
                     peer="solana-rpc.publicnode.com", observed_utc=T+86401, inventory="digest")
        with patch.object(transport.time, "time", return_value=T+90000):
            transport.check_frame(frame, info)
            for change in ({"slots":[2, 3, 2]}, {"slots":[2, 7, 6]}, {"slots":[2, 9]},
                           {"peer":"other"}, {"observed_utc":T}, {"inventory":"wrong"}):
                with self.assertRaises(ValueError):
                    transport.check_frame(dict(frame, **change), info)
            src = self.folder / "saved.json"
            store.atomic(src, frame)
            with self.assertRaisesRegex(ValueError, "scored"):
                transport.saved_frame(self.folder, self.folder, info, src, scored=True)
            frozen, meta = transport.saved_frame(self.folder, self.folder, info, src, scored=False)
            self.assertEqual(meta["frame_sha256"], store.sha(src))
            self.assertEqual(transport.subset(frozen, 3, 7), [3, 7])
            with self.assertRaisesRegex(ValueError, "outside"):
                transport.subset(frozen, 1, 3)
            self.assertEqual(transport.saved_frame(self.folder, self.folder, info, None, True),
                             (frozen, meta))
            store.atomic(src, dict(frame, slots=[2, 3, 8]))
            with self.assertRaisesRegex(ValueError, "conflicting"):
                transport.saved_frame(self.folder, self.folder, info, src, scored=False)

    def test_relay_refuses_writes_nonfinal_and_out_of_frame(self):
        relay = transport.Relay(dict(start=3, end=6, slots=[3, 5, 6]))
        def request(method, params):
            return relay.request(store.dumps(dict(id=1, jsonrpc="2.0", method=method, params=params)))
        with patch.object(relay,"fetch") as fetch:
            for method, params in [("sendTransaction", ["test"]), ("getBlock", [4, transport.OPTIONS]),
                                   ("getBlock", [5, dict(transport.OPTIONS, commitment="confirmed")]),
                                   ("getBlocks", [1, 6, {"commitment":"finalized"}])]:
                with self.assertRaises(ValueError):
                    request(method,params)
            fetch.assert_not_called()
            code, body = request("getBlocks", [3, 5, {"commitment":"finalized"}])
            self.assertEqual((code, json.loads(body)["result"]), (200, [3,5]))
            error = b'{"jsonrpc":"2.0","id":1,"error":{"code":-32009}}'
            fetch.return_value = (200,error)
            self.assertEqual(request("getBlock", [5, transport.OPTIONS]), (200,error))

    def test_preserved_frame_compares_every_slot_even_outside_draw(self):
        client = FakeRPC()
        slots = list(range(1, 1001))
        draw = random.Random(DAY+"-random").sample(slots, 300)
        rep = dict(slot_range=[1,1000], per_block={str(s): {} for s in draw},
                   produced_slots=len(slots), label=DAY, window=[T,T+86400])
        preserved = dict(start=1, end=1000, slots=[s for s in slots if s != next(
            i for i in range(1,1001) if i not in draw)])
        with self.assertRaisesRegex(ValueError, "full preserved slot list"):
            daily.corroborate_frame(rep, client, preserved)

    def test_late_unmodified_validator_keeps_small_failed_draw_and_rpc_error(self):
        self.write([1],T,validator.KINDS)
        self.write([4],T+86340,validator.KINDS)
        store.atomic(self.folder/"layout.json",dict(started=T-1,layout="q000-minute-v1"))
        (self.folder/"recorder_log.txt").write_text(
            "2026-12-17T00:00:00+00:00 start pump_recorder v3.1 2026-12-17\n")
        snap = daily.freeze_inputs(self.folder, DAY, T+90000)
        frame = self.folder / "captured.json"
        store.atomic(frame, dict(peer="solana-rpc.publicnode.com", day=DAY,
            inventory=store.sha(snap/"members.json"), observed_utc=T+86490,
            start=1, end=4, slots=[1,2,3,4]))
        peer = FakeRPC()
        peer.peer = "api.mainnet-beta.solana.com"
        peer.call = lambda m,p: T if p[0] == 1 else T+86399
        fetched = []
        def block(relay, body):
            slot = json.loads(body)["params"][0]
            fetched.append(slot)
            if slot == 3:
                return 200, b'{"jsonrpc":"2.0","id":1,"error":{"code":-32009}}'
            tx = dict(meta=dict(err="failed"), transaction=dict(
                signatures=[f"sig{slot}fail"], message=dict(accountKeys=[events.PUMP])))
            return 200, store.dumps(dict(jsonrpc="2.0", id=1, result=dict(transactions=[tx])))
        with patch.object(transport.Relay, "fetch", block), patch.object(
                daily, "Client", return_value=peer), patch.object(transport.time, "time", return_value=T+90000):
            daily.daily(self.folder, DAY, T+90000, frame)
            daily.daily(self.folder, DAY, T+90001)
            info, report, _ = daily.verify_archive(self.folder, DAY)
        self.assertEqual(fetched, [1,2,3,4])
        self.assertFalse(report["passed"])
        self.assertEqual(report["per_block"]["3"], "unavailable")
        self.assertEqual(info["block_reader"], peer.peer)
        self.assertNotEqual(info["reader"], peer.peer)
        self.assertEqual(info["frame_sha256"], store.sha(frame))

    def test_independent_reader_for_frame_and_legacy_report(self):
        self.assertEqual(daily.validation_endpoint(self.folder, scored=True), daily.MAINNET)
        self.assertFalse((self.folder/"reader.json").exists())
        with patch.object(daily, "corroborate_frame", return_value="ok") as verify:
            daily.corroborate({}, public_rpc.DEFAULT)
            self.assertEqual(verify.call_args.args[1].peer, "api.mainnet-beta.solana.com")
            daily.corroborate({}, daily.MAINNET)
            self.assertEqual(verify.call_args.args[1].peer, "solana-rpc.publicnode.com")
        with patch.object(daily, "Client", return_value=public_rpc.Client(daily.MAINNET)):
            with self.assertRaisesRegex(ValueError, "own frame"):
                daily.corroborate({}, daily.MAINNET)

    def test_clock_boundary_and_safety_reserve(self):
        self.write([1],T)
        store.atomic(self.folder/"layout.json",dict(started=T-1,layout="q000-minute-v1"))
        before = health.snapshot(self.folder, T+65)
        self.assertIsNone(before["storage"]["estimated_days_left"])
        self.assertEqual(before["gate"]["consecutive_days"], 0)
        self.assertTrue(any("heartbeat" in e for e in before["issues"]))
        late = health.snapshot(self.folder, T+86400+9*3600)
        self.assertIn("daily audit overdue", late["issues"])
        self.assertIn("recovery is more than 90 minutes behind", late["issues"])

    def test_health_catches_internal_gaps_after_live_traffic_resumes(self):
        self.write([1], T)
        self.write([2], T+180)
        self.write([3], T+360)
        store.atomic(self.folder/"layout.json",dict(started=T,layout="q000-minute-v1"))
        now = T + 420
        store.atomic(self.folder/"status.json",dict(last_message={"x/c":now,"x/a":now}))
        report = health.snapshot(self.folder, now)
        self.assertEqual(report["index_continuity"],
                         dict(expected_minutes=5, unindexed_minutes=3, longest_gap_minutes=2,
                              latest_gap=DAY+"_0004",through=DAY+"_0004"))
        self.assertEqual(report["storage"]["missing_minutes"],0)
        self.assertTrue(any("without an index" in m for m in report["issues"]))
        self.assertNotIn("no recently sealed minute", report["issues"])

    def test_index_grace_period_partial_start_and_rolling_cutoff(self):
        self.assertEqual(health.index_continuity(set(),T,T+179.9)["expected_minutes"],0)
        self.assertEqual(health.index_continuity(set(),T,T+180)["unindexed_minutes"],1)
        self.assertEqual(health.index_continuity(set(),T+0.1,T+180)["expected_minutes"],0)
        recent = {store.utc(T+i*60) for i in range(1,1441)}
        self.assertEqual(health.index_continuity(recent,T,T+86400+180)["unindexed_minutes"],0)
        self.assertEqual(health.index_continuity(recent,T,T+86400+120)["unindexed_minutes"],1)

    def archive_fixture(self):
        self.write([1, 2, 3], T, validator.KINDS)
        self.write([101], T+86340, validator.KINDS)
        store.atomic(self.folder/"layout.json", dict(started=T-1, layout="q000-minute-v1"))
        members = {}
        info = daily.intake(self.folder, DAY, T+90000, members)
        inventory = self.folder/"audit"/"inputs"/f"{DAY}.json"
        report = self.folder/"validation"/f"{DAY}.json"
        store.atomic(inventory, members)
        store.atomic(report, dict(day=DAY))
        info.update(verified=True, report_sha256=store.sha(report), inventory_sha256=store.sha(inventory))
        store.atomic(self.folder/"audit"/f"{DAY}.json", info)
        name = f"rec3_{DAY}_0000.jsonl.gz"
        move = dict(day=DAY, version=1, report_sha256=store.sha(report),
                    inventory_sha256=store.sha(inventory), members={name:members[name]})
        return self.folder/name, self.folder/"audit"/"moves"/f"{DAY}-01.json", move

    def test_move_cannot_reduce_estimated_daily_rate_or_hide_lost_data(self):
        f, receipt, move = self.archive_fixture()
        now = T + 90000
        def storage():
            return health.snapshot(self.folder, now)["storage"]
        original = storage()
        size = f.stat().st_size
        store.atomic(receipt, move)
        self.assertEqual(storage(), original)  # a local file must not count twice
        f.rename(self.folder/"external")
        after = storage()
        self.assertEqual(health.snapshot(self.folder,T+180)["index_continuity"]["unindexed_minutes"],0)
        self.assertEqual(after["bytes_per_day"], original["bytes_per_day"])
        self.assertEqual(after["live_bytes"] + after["moved_bytes"], original["live_bytes"])
        self.assertEqual((after["moved_minutes"],after["moved_bytes"],after["missing_minutes"]),(1,size,0))
        receipt.unlink()
        self.assertEqual(storage()["missing_minutes"], 1)
        self.assertEqual(storage()["bytes_per_day"], original["bytes_per_day"])
        self.assertTrue(any("missing without" in m for m in health.snapshot(self.folder, now)["issues"]))

    def test_receipts_must_match_an_issued_day_and_cannot_replace_recordings(self):
        f, receipt, move = self.archive_fixture()
        info = store.read(self.folder/"audit"/f"{DAY}.json")
        inventory = self.folder/"audit"/"inputs"/f"{DAY}.json"
        f.rename(self.folder/"external")
        for updates in ({"inventory_sha256":"wrong"}, {"report_sha256":"wrong"}, {"members":{}},
                        {"members":{f.name:"wrong"}}, {"members":{"../other":"bad"}}, {"day":"20261218"}):
            store.atomic(receipt, dict(move, **updates))
            snap = health.snapshot(self.folder, T+90000)
            self.assertEqual(snap["storage"]["missing_minutes"], 1)
            self.assertTrue(any("unverified archive" in m for m in snap["issues"]))
        store.atomic(receipt, move)
        with self.assertRaisesRegex(ValueError, "complete archive"):
            daily.check_view(self.folder, info, inventory)
        store.atomic(self.folder/"audit"/f"{DAY}.json", dict(info, verified=False))
        self.assertEqual(health.snapshot(self.folder, T+90000)["storage"]["moved_minutes"], 0)

    def test_admission_distinguishes_midday_gap_from_cropped_edges(self):
        self.write([1],T,validator.KINDS)
        store.atomic(self.folder/"layout.json",dict(started=T-1,layout="q000-minute-v1"))
        self.assertFalse(daily.intake(self.folder,DAY,T+90000)["eligible"])
        self.write([100],T+86340,validator.KINDS)
        info = daily.intake(self.folder,DAY,T+90000)
        self.assertTrue(info["eligible"])  # in the sample frame; passes nothing yet
        self.assertEqual(info["missing_minutes"], 1438)
        with self.assertRaisesRegex(ValueError, "settled"):
            daily.intake(self.folder,DAY,T+86400)

    def test_stale_seven_day_output_cannot_escape_as_a_current_pass(self):
        f = self.folder/"validation"/f"{DAY}.json"
        report = dict(recorder_versions=["v3"],passed=True,random=dict(blocks_ok=300,
                      **{k:dict(ci_low=1.0) for k in validator.KINDS}))
        for offset in range(7):
            day = time.strftime("%Y%m%d",time.gmtime(T-86400*offset))
            f = self.folder/"validation"/f"{day}.json"
            store.atomic(f,report)
            store.atomic(self.folder/"audit"/f"{day}.json",dict(day=day,verified=True,
                         eligible=True,report_sha256=store.sha(f)))
        daily.summary(self.folder,"20261218")
        status = store.read(self.folder/"q000_status.json")
        self.assertEqual(status["current_consecutive_days"],0)
        report["passed"]=False
        store.atomic(f,report)
        with self.assertRaisesRegex(ValueError,"inconsistent"):
            daily.summary(self.folder,"20261218")
        self.assertEqual(store.sha(self.folder/"q000_results.json"),status["summary_sha256"])

    def test_frozen_input_view_is_stable_during_recovery(self):
        self.write([1],T,validator.KINDS)
        self.write([100],T+86340,validator.KINDS)
        store.atomic(self.folder/"layout.json",dict(started=T-1,layout="q000-minute-v1"))
        snap = daily.freeze_inputs(self.folder,DAY,T+90000)
        self.assertEqual(len(list(snap.glob("rec3*gz"))), 2)
        digest = store.sha(snap/"recorder_log.txt")
        (self.folder/"recorder_log.txt").write_text("new log entry")
        self.write([23],T+600,validator.KINDS)
        again = daily.freeze_inputs(self.folder,DAY,T+90001)
        self.assertEqual(again, snap)
        self.assertEqual(len(list(again.glob("rec3*gz"))), 2)
        self.assertEqual(store.sha(again/"recorder_log.txt"), digest)
        next(again.glob("rec3*gz")).write_bytes(b"mutated")
        with self.assertRaisesRegex(ValueError, "member changed"):
            daily.freeze_inputs(self.folder,DAY,T+90002)

    def test_missing_original_intake_cannot_be_replaced(self):
        store.atomic(self.folder/"audit"/f"{DAY}.json", dict(day=DAY,eligible=True))
        with self.assertRaisesRegex(ValueError,"original intake"):
            daily.daily(self.folder,DAY,T+90000)

    def test_retry_only_an_unavailable_peer(self):
        with patch.object(daily.time, "sleep") as wait, patch.object(
                daily, "corroborate_frame", side_effect=[public_rpc.Unavailable("offline"), "ok"]):
            self.assertEqual(daily.corroborate({}), "ok")
            wait.assert_called_once_with(90)
        with patch.object(daily.time, "sleep") as wait, patch.object(
                daily, "corroborate_frame", side_effect=ValueError("disagree")):
            with self.assertRaisesRegex(ValueError, "disagree"):
                daily.corroborate({})
            wait.assert_not_called()

    def test_retry_reuses_finalized_pages_only_within_one_check(self):
        client = FakeRPC()
        slots = list(range(1, 10201))
        selected = random.Random(DAY+"-random").sample(slots, 300)
        rep = dict(slot_range=[1, 10200], per_block={str(s): {} for s in selected},
                   produced_slots=len(slots), label=DAY, window=[T, T+86400])
        frame = dict(start=1, end=10200, slots=slots)
        client.call = lambda m,p: T if p[0] == 1 else T+86398
        ranges = []
        def produced(lo, hi):
            ranges.append((lo, hi))
            if len(ranges) == 3:
                raise public_rpc.Unavailable("last page timed out")
            return list(range(lo, hi+1))
        client.produced = produced
        pages = [(1, 5000), (5001, 10000), (10001, 10200)]
        with patch.object(daily, "Client", return_value=client), patch.object(daily.time, "sleep") as wait:
            self.assertEqual(daily.corroborate(rep, preserved=frame)["checked_produced_slots"], len(slots))
            wait.assert_called_once_with(90)
            self.assertEqual(ranges, pages + pages[-1:])
            daily.corroborate(rep, preserved=frame)
            self.assertEqual(ranges, pages + pages[-1:] + pages)
            ranges.clear()
            with self.assertRaisesRegex(ValueError, "preserved"):
                daily.corroborate(rep, preserved=dict(frame, slots=slots[1:]))
            self.assertEqual(ranges, pages[:1])
            wait.assert_called_once_with(90)

    def test_complete_frozen_day_is_published_once_after_verification(self):
        self.write([1],T,validator.KINDS)
        self.write([1000],T+86340,validator.KINDS)
        store.atomic(self.folder/"layout.json",dict(started=T-1,layout="q000-minute-v1"))
        slots = sorted(random.Random(DAY+"-random").sample(range(1,1001),300))
        per = {str(s):{k:[1,1] for k in validator.KINDS} for s in slots}
        rep = dict(label=DAY, tool=validator.VERSION, slot_range=[1,1000], produced_slots=1000,
                   window=list(daily.bounds(DAY)), threshold=0.99, min_blocks=300,
                   drops=0, reconnect=validator.summarise({},DAY+"-boot2"),
                   recorder_versions=["v3.1"], per_block=per, passed=True,
                   random=validator.summarise(per, f"{DAY}-boot"))
        snap = daily.freeze_inputs(self.folder,DAY,T+90000)
        # Simulate a crash just after the validator wrote its file.
        store.atomic(snap/"validation"/f"{DAY}.json",rep)
        client = FakeRPC()
        client.call = lambda m,p: T if p[0]==1 else T+86399
        with patch.object(daily,"Client",return_value=client):
            daily.daily(self.folder,DAY,T+90000)
            daily.daily(self.folder,DAY,T+90020)
        self.assertFalse(snap.exists())
        self.assertTrue((self.folder/"rec3_20261217_0000.jsonl.gz").exists())
        self.assertEqual(store.read(self.folder/"q000_status.json")["current_consecutive_days"],1)
        with (self.folder/"recorder_log.txt").open("a") as log:
            log.write("subsequent day\n")
        daily.verify_archive(self.folder, DAY)
        with patch.object(daily, "check_recovery_history", side_effect=ValueError("receipts absent")):
            with self.assertRaisesRegex(ValueError, "receipts absent"):
                daily.verify_archive(self.folder, DAY)
        idx = self.folder/"index"/f"{DAY}_0000.json"
        saved = idx.read_bytes()
        store.atomic(idx, dict(store.read(idx), hi=4))
        with self.assertRaisesRegex(ValueError, "indexes changed"):
            daily.verify_archive(self.folder, DAY)
        idx.write_bytes(saved)
        (self.folder/"rec3_20261217_0000.jsonl.gz").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "member changed"):
            daily.verify_archive(self.folder, DAY)

    def test_daily_fails_closed_on_tampering(self):
        per = {s:{k:[1,1] for k in validator.KINDS} for s in range(300)}
        rep = dict(label=DAY, tool=validator.VERSION, slot_range=[0,299], produced_slots=300,
                   window=list(daily.bounds(DAY)), threshold=0.99, min_blocks=300,
                   drops=0, reconnect=validator.summarise({},DAY+"-boot2"),
                   recorder_versions=["v3.1"], per_block=per, passed=True,
                   random=validator.summarise(per, f"{DAY}-boot"))
        daily.verify_report(rep, DAY)
        with self.assertRaises(ValueError):
            daily.verify_report(dict(rep, passed=False), DAY)
        with self.assertRaises(ValueError):
            daily.verify_report(dict(rep, threshold=0.98), DAY)
        with self.assertRaisesRegex(ValueError,"reconnect"):
            daily.verify_report(dict(rep, reconnect=dict(rep["reconnect"], blocks_ok=61)), DAY)
        per[20]["c"]=[2,1]
        with self.assertRaises(ValueError):
            daily.verify_report(rep, DAY)


if __name__ == "__main__":
    unittest.main()
