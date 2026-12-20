#!/usr/bin/env python3
"""Q000 live collector. See docs/Q000-operations.md for layout, limits and restart instructions.

Keep failures and trade, launch and pool events, including non-SOL quotes. A
mention does not establish the fee payer or identify the failing instruction.
Store r (first receipt, ms) and s (slot) separately. The frozen v3 reader
uses the same rec3_YYYYMMDD_HHMM.jsonl.gz format, now sealed each minute.
"""
import argparse
import asyncio
import base64
import fcntl
import json
import signal
import sys
import time
from collections import Counter, OrderedDict
from pathlib import Path
from urllib.parse import urlsplit

import websockets

import events as E
from q000_store import DISK_EXIT, LowSpace, Stream, Writer, atomic, check_space, gzip, loads, read, sha
from venue import event

VERSION = "pump_recorder v3.1 2026-12-17"
PROGRAMS = {"c": E.PUMP, "a": E.AMM}
SHORT = {v: k for k, v in PROGRAMS.items()}


def parse_logs(logs):
    """-> (event byte strings emitted by pump.fun/PumpSwap, instruction names, truncated?)"""
    stack, evs, names, trunc = [], [], [], False
    for line in logs:
        if line.startswith("Program data: "):
            if stack and stack[-1] in SHORT:
                try: evs.append(base64.b64decode(line[14:]))
                except ValueError: pass
            continue
        if line.startswith("Program log: Instruction: "):
            if stack and stack[-1] in SHORT: names.append(SHORT[stack[-1]] + ":" + line[26:].strip())
            continue
        if line.startswith("Log truncated"):
            trunc = True; continue
        p = line.split(" ")
        if len(p) >= 3 and p[0] == "Program":
            if p[2] == "invoke": stack.append(p[1])
            elif p[2] in ("success", "failed") or p[2].startswith("failed"):
                if stack: stack.pop()
    return evs, names, trunc


def tx_rows(slot, sig, err, logs, recv_ms, anomalies=None):
    """One transaction's log notification -> rows (shared with the tests)."""
    if err is not None and not any(line.startswith("Program log: Instruction: ") for line in logs):
        return [dict(s=slot, g=sig, r=recv_ms, k="fail", err=err, p="?", ix=[])]
    evs, names, trunc = parse_logs(logs)
    if err is not None:
        progs = "".join(sorted({n[0] for n in names})) or "?"
        return [dict(s=slot, g=sig, r=recv_ms, k="fail", err=err, p=progs, ix=names)]
    rows = []
    for d in evs:
        row = event(d, anomalies)
        if row is None: continue
        rows.append(dict(s=slot, g=sig, n=len(rows), r=recv_ms, **row))
    if trunc:
        rows.append(dict(s=slot, g=sig, r=recv_ms, k="trunc"))
    return rows


class Shared:
    def __init__(self, w):
        self.w = w
        self.seen = OrderedDict()
        self.last = {}
        self.slots = {}
        self.c = Counter()
        self.high = 0
        self.warm_cache()
        self.first = time.time()

    def warm_cache(self):
        # A reconnect may replay the tail, including after a process restart.
        # Rehydrate the same bounded cache from immutable members only.
        for path in sorted(self.w.index.glob("????????_????.json"))[-6:]:
            idx = read(path)
            if idx["start"] < time.time() - 360:
                continue
            member = self.w.folder / f"rec3_{path.stem}.jsonl.gz"
            if sha(member) != idx["sha256"]:
                raise RuntimeError(f"bad digest: {member.name}")
            self.high = max(self.high, idx["hi"])
            with gzip.open(member, "rb") as data:
                for line in data:
                    self.remember(loads(line)["g"])

    def remember(self, sig):
        self.seen[sig] = None
        if len(self.seen) > 400_000:
            self.seen.popitem(last=False)

    def handle(self, raw, now, name, program, stream):
        try:
            res = loads(raw)["params"]["result"]
            slot, val = res["context"]["slot"], res["value"]
            sig = val["signature"]
            if (type(slot) is not int or slot < 0 or not isinstance(sig, str) or not sig
                    or "err" not in val or not isinstance(val.get("logs"), list)):
                raise FeedError("invalid logs notification")
        except (KeyError, TypeError, ValueError) as exc:
            raise FeedError("missing log notification") from exc
        self.last[name] = now
        self.slots[name] = slot
        self.high = max(slot, self.high)
        # Delayed delivery on one socket mustn't turn an already repaired outage
        # into duplicate data. Such slots remain unproven on this socket.
        if self.high - slot > 1024:
            self.c["stale"] += 1
            return
        self.w.observe(slot, stream, program, now)  # BEFORE dedup: each stream matters
        if sig in self.seen:
            self.c["dups"] += 1
            return
        self.remember(sig)
        rows = tx_rows(slot, sig, val.get("err"), val.get("logs") or [], int(now * 1000),
                       self.w.anomalies)
        self.c["tx"] += 1
        for row in rows:
            self.w.write(row)
            self.c[row["k"]] += 1

    async def heartbeat(self):
        while True:
            await asyncio.sleep(30)
            check_space(self.w.folder)
            now = time.time()
            status = dict(version=VERSION, updated=now, last_message=self.last,
                          last_slot=self.slots, counts=dict(self.c))
            atomic(self.w.folder / "status.json", status)
            self.w.note(f"last 30s: {dict(self.c)}")
            self.c.clear()
            for k in PROGRAMS:
                last = max([self.first] + [v for n, v in self.last.items() if n.endswith("/" + k)])
                if now - last > 120:
                    raise RuntimeError(f"no messages on {k} for >120s; restarting")


class FeedError(Exception):
    pass


async def worker(name, url, k, sh):
    last_msg = None
    backoff = 1
    while True:
        try:
            async with websockets.connect(url, open_timeout=15, close_timeout=3,
                                          max_size=2**25, ping_interval=20, ping_timeout=30) as ws:
                req = {"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
                       "params": [{"mentions": [PROGRAMS[k]]}, {"commitment": "confirmed"}]}
                await ws.send(json.dumps(req))
                try:
                    ack = loads(await asyncio.wait_for(ws.recv(), 15))
                except ValueError as exc:
                    raise FeedError("bad subscription reply") from exc
                if not isinstance(ack, dict) or ack.get("id") != 1 or type(ack.get("result")) is not int:
                    raise FeedError("subscription rejected")
                stream = Stream()
                first = True
                while True:
                    raw = await asyncio.wait_for(ws.recv(decode=False), timeout=30)
                    now = time.time()
                    if first and last_msg:
                        sh.w.note(f"[{name}] reconnected after {now - last_msg:.1f}s")
                    first = False
                    last_msg = now
                    backoff = 1
                    sh.handle(raw, now, name, k, stream)
        except (websockets.WebSocketException, TimeoutError, ConnectionError, FeedError, OSError) as e:
            # Only network failures are recoverable here. Never disguise storage
            # errors (disk full, read-only mount, permissions) as flaky sockets.
            if isinstance(e, OSError) and (e.filename or e.errno in (5, 13, 28, 30, 122)):
                raise
            sh.w.note(f"[{name}] connection dropped ({type(e).__name__}); retry in {backoff}s")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)


async def run(rpcs, folder):
    w = Writer(folder)
    stop = asyncio.Event()
    sh = Shared(w)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    hosts = [urlsplit(url).hostname for url in rpcs]  # credentials and paths stay out of logs
    w.note(f"start {VERSION} sources={hosts} programs={list(PROGRAMS)}")
    tasks = [asyncio.create_task(stop.wait()), asyncio.create_task(sh.heartbeat())]
    try:
        for i, url in enumerate(rpcs):
            for k in PROGRAMS:
                tasks.append(asyncio.create_task(worker(f"{hosts[i]}-{i}/{k}", url, k, sh)))
                await asyncio.sleep(0.75)
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        w.note("stopped")
        w.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rpc", default="wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com")
    ap.add_argument("--out", default="rec3_data")
    a = ap.parse_args()
    root = Path(a.out)
    root.mkdir(parents=True, exist_ok=True)
    with (root / "capture.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            asyncio.run(run([url.strip() for url in a.rpc.split(",") if url.strip()], root))
        except LowSpace as exc:
            print(exc, file=sys.stderr)
            sys.exit(DISK_EXIT)
