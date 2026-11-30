"""Blind market replay (SG cycle 2, amendment E).

A clock-driven environment over the 15 Oct canonical data. A research policy sees only what had
happened up to the clock: launches (with the streaming lexical-family row computed at that moment)
and landed curve trades. It cannot rewind, cannot read past the clock, and cannot see outcome
labels until `reveal()` after the clock reaches the end.

Modes:
  canonical    every landed trade, visible at its block time (historical reconstruction).
  information  visible at block time + `delay_s` (a stand-in for live receipt latency; the recorder
               audit measured median 7.66 s, p90 34.17 s on Don's Mac, L26). Signals must use this mode.

Data are read lazily per window through DuckDB, so a full day does not have to sit in memory.
"""
from __future__ import annotations
import duckdb
from narrative.families import Launch
from narrative.stream import FamilyTracker

UP = "/home/claude/upstream_r3/up*.parquet"
LAUNCH = "/home/claude/kol/oct/launches.parquet"


class Locked(Exception):
    pass


class BlindReplay:
    def __init__(self, start: int, end: int, mode: str = "information", delay_s: int = 8,
                 launch_path: str = LAUNCH, trade_glob: str = UP, con=None):
        assert mode in ("canonical", "information")
        self.start, self.end, self.mode = start, end, mode
        self.delay = delay_s if mode == "information" else 0
        self.now = start
        self.con = con or duckdb.connect()
        self.lp, self.tg = launch_path, trade_glob
        self.tracker = FamilyTracker()
        self._seen_launch_cut = start - 1
        # warm the tracker with launches before start (they were public history at `start`)
        for r in self._launches(None, start - 1 - self.delay):
            self.tracker.add(r)
        self._seen_launch_cut = start - 1

    def _launches(self, lo, hi):
        w = f"ts <= {hi}" + (f" and ts > {lo}" if lo is not None else "")
        rows = self.con.sql(f"select ts, slot, idx, mint, name, symbol from '{self.lp}' where {w} "
                            f"order by slot, idx, mint").fetchall()
        return [Launch(int(a), int(b), int(c), d, e if isinstance(e, str) else None, f if isinstance(f, str) else None)
                for a, b, c, d, e, f in rows]

    def advance(self, to_ts: int) -> dict:
        """Move the clock forward and return everything that became visible in (now, to_ts]."""
        if to_ts <= self.now:
            raise ValueError("the clock only moves forward")
        to_ts = min(to_ts, self.end)
        lo, hi = self.now - self.delay, to_ts - self.delay        # visibility = event ts + delay
        launches = [self.tracker.add(l) for l in self._launches(lo, hi)]
        trades = self.con.sql(
            f"select ts, slot, idx, mint, side, sol_lamports, r3 from '{self.tg}' "
            f"where venue = 'curve' and not failed and ts > {lo} and ts <= {hi} order by slot, idx").fetchall()
        self.now = to_ts
        for t in trades:
            assert t[0] + self.delay <= self.now
        for l in launches:
            assert l["ts"] + self.delay <= self.now
        return dict(now=self.now, launches=launches, trades=trades)

    def reveal(self, sql: str):
        """Outcome queries are locked until the replay has reached its end."""
        if self.now < self.end:
            raise Locked("outcomes are hidden until the replay ends")
        return self.con.sql(sql).df()
