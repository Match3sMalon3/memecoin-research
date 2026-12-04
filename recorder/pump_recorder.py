#!/usr/bin/env python3
"""
pump_recorder.py v3 (4 Dec 2026): record pump.fun curve trades, PumpSwap trades and failed attempts, for free.

What changed from v2 (kept as pump_recorder_v2.py), for Q000:
- PumpSwap (pAMM...) trades are recorded, not only the bonding curve: most retail losses after graduation happen there.
- Failed pump.fun / PumpSwap transactions are recorded (v2 dropped them; measured 4 Dec: 46% of curve and 26% of
  PumpSwap transactions fail). Logs do not name the signer, so a failed row holds slot, signature, error and the
  instruction names; the wallet and its fees come from getTransaction when a study needs them.
- Events are decoded from pump.fun's official IDLs (recorder/events.py), so the quote mint of every curve trade and
  every field pump.fun adds later are kept. Curves quoted in a token other than SOL are recorded, not skipped.
- Only "Program data:" lines emitted by the pump.fun or PumpSwap program are decoded (the log invoke stack is
  followed), so another program cannot inject a look-alike event.
- Transactions whose logs were truncated by the node are marked (k=trunc) so the block backfill can recover them.
- Token creations, curve-to-pool migrations and pool creations are recorded, so every PumpSwap pool maps to a mint.

Output: OUT/rec3_YYYYMMDD_HHMM.jsonl.gz (UTC hour of receipt; MM=00), one JSON object per line. Common fields:
  s slot, g signature, n event ordinal within the transaction, r receive time (ms); then the row from events.py
  (k = c | a | new | mig | pool), or k=fail {err, p (programs), ix (instruction names)}, or k=trunc.
OUT/recorder_log.txt: per-minute counts and every connection drop/reconnect with times (read by the validator).
OUT/status.json: last message time per connection (for monitoring).

Run:  python3 pump_recorder.py --out /data/rec3
"""
import argparse, asyncio, base64, gzip, json, os, signal, time
from collections import OrderedDict
from datetime import datetime, timezone

import websockets
import events as E

VERSION = "pump_recorder v3 2026-12-04"
PROGRAMS = {"c": E.PUMP, "a": E.AMM}
SHORT = {E.PUMP: "c", E.AMM: "a"}
CHUNK_MIN = int(os.environ.get("REC_CHUNK_MINUTES", "60"))   # file length; 60 in production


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


def tx_rows(slot, sig, err, logs, recv_ms):
    """One transaction's log notification -> rows (shared with the tests)."""
    evs, names, trunc = parse_logs(logs)
    if err is not None:
        progs = "".join(sorted({n[0] for n in names})) or "?"
        return [dict(s=slot, g=sig, r=recv_ms, k="fail", err=err, p=progs, ix=names)]
    rows = []
    for d in evs:
        row = E.decode(d)
        if row is None: continue
        rows.append(dict(s=slot, g=sig, n=len(rows), r=recv_ms, **row))
    if trunc:
        rows.append(dict(s=slot, g=sig, r=recv_ms, k="trunc"))
    return rows


class Writer:
    def __init__(self, folder):
        self.folder = folder; os.makedirs(folder, exist_ok=True)
        self.hour = None; self.f = None
        self.log = open(os.path.join(folder, "recorder_log.txt"), "a", buffering=1)

    def write(self, row):
        now = datetime.now(timezone.utc)
        h = now.strftime("%Y%m%d_%H") + f"{now.minute - now.minute % CHUNK_MIN:02d}"
        if h != self.hour:
            if self.f: self.f.close()
            self.f = gzip.open(os.path.join(self.folder, f"rec3_{h}.jsonl.gz"), "at", compresslevel=5)
            self.hour = h
        self.f.write(json.dumps(row, separators=(",", ":")) + "\n")

    def note(self, msg):
        line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
        print(line, flush=True); self.log.write(line + "\n")

    def close(self):
        if self.f: self.f.close()


class Shared:
    def __init__(self, w):
        self.w = w; self.seen = OrderedDict(); self.last = {}; self.t_report = time.time()
        self.c = dict(tx=0, failed=0, rows=0, dups=0, trunc=0)

    def handle(self, raw, now):
        res = json.loads(raw).get("params", {}).get("result", {})
        val = res.get("value", {}); sig = val.get("signature")
        if not sig: return
        if sig in self.seen: self.c["dups"] += 1; return
        self.seen[sig] = None
        if len(self.seen) > 400_000: self.seen.popitem(last=False)
        rows = tx_rows(res["context"]["slot"], sig, val.get("err"), val.get("logs") or [], int(now * 1000))
        self.c["tx"] += 1; self.c["failed"] += val.get("err") is not None
        for r in rows:
            self.w.write(r); self.c["rows"] += 1; self.c["trunc"] += r["k"] == "trunc"
        if now - self.t_report >= 60:
            self.w.note("last 60s: " + ", ".join(f"{k}={v}" for k, v in self.c.items()))
            self.c = dict.fromkeys(self.c, 0); self.t_report = now
            tmp = os.path.join(self.w.folder, "status.json.tmp")
            json.dump(dict(version=VERSION, updated=now, last_message=self.last), open(tmp, "w"))
            os.replace(tmp, os.path.join(self.w.folder, "status.json"))


async def worker(name, rpc, program, sh, stop):
    w = sh.w; last_msg = None; backoff = 1
    while not stop.is_set():
        try:
            async with websockets.connect(rpc, open_timeout=20, max_size=2**25, ping_interval=20, ping_timeout=30) as ws:
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
                                          "params": [{"mentions": [program]}, {"commitment": "confirmed"}]}))
                await ws.recv()
                if last_msg: w.note(f"[{name}] reconnected after {time.time() - last_msg:.1f}s")
                backoff = 1
                while not stop.is_set():
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=30)
                    except asyncio.TimeoutError:
                        w.note(f"[{name}] no data for 30s, reconnecting"); break
                    now = time.time(); last_msg = now; sh.last[name] = now
                    sh.handle(raw, now)
        except Exception as e:
            w.note(f"[{name}] connection dropped ({type(e).__name__}); retry in {backoff}s")
            await asyncio.sleep(backoff); backoff = min(backoff * 2, 30)


async def run(rpcs, folder):
    w = Writer(folder); stop = asyncio.Event(); sh = Shared(w)
    loop = asyncio.get_running_loop()
    for s in (signal.SIGINT, signal.SIGTERM):
        try: loop.add_signal_handler(s, stop.set)
        except NotImplementedError: pass
    w.note(f"start {VERSION} sources={[r.split('?')[0] for r in rpcs]} programs={list(PROGRAMS)}")
    tasks = []
    for r in rpcs:
        host = r.split("//")[-1].split("/")[0].split("?")[0]
        for k, prog in PROGRAMS.items():
            tasks.append(asyncio.create_task(worker(f"{host}/{k}", r, prog, sh, stop)))
            await asyncio.sleep(2)      # stagger so reconnects rarely coincide
    await stop.wait()
    for t in tasks: t.cancel()
    w.note("stopped"); w.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rpc", default="wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com",
                    help="comma-separated Solana websocket URLs; all are recorded in parallel and duplicates removed")
    ap.add_argument("--out", default="rec3_data")
    a = ap.parse_args()
    asyncio.run(run([u.strip() for u in a.rpc.split(",") if u.strip()], a.out))
