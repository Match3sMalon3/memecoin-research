#!/usr/bin/env python3
"""
pump_recorder.py — record every pump.fun bonding-curve trade, for free.

Listens to pump.fun's on-chain program logs through free Solana RPC websockets
(Solana Foundation public endpoint + PublicNode by default, recorded in parallel
with duplicates removed), decodes each TradeEvent (field layout checked against
pump.fun's official IDL), and appends one compact line per trade to hourly gzip files.

Run:   pip3 install websockets
       caffeinate -is python3 pump_recorder.py            (keeps the Mac awake)
Stop:  Ctrl+C

Output: ./pump_data/pump_YYYYMMDD_HH.jsonl.gz (UTC hours), one JSON array per trade:
  [recv_ms, slot, signature, mint, is_buy, sol, tokens, user, block_ts,
   v_sol, v_tokens, real_sol, protocol_fee_sol, creator_fee_sol, creator]
plus ./pump_data/recorder_log.txt with connection gaps and per-minute counts.
"""
import argparse, asyncio, base64, gzip, hashlib, json, os, signal, struct, time
from datetime import datetime, timezone

import websockets

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b: bytes) -> str:
    n = int.from_bytes(b, "big"); s = ""
    while n:
        n, r = divmod(n, 58); s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def decode_trade(b: bytes):
    """pump.fun TradeEvent (Anchor): fixed-layout prefix, verified against live data."""
    if len(b) < 225 or b[:8] != TRADE_EVENT:
        return None
    u = lambda o: struct.unpack_from("<Q", b, o)[0]
    v_sol = u(97) / 1e9
    if v_sol <= 0:  # curves quoted in a token other than SOL
        return None
    return [b58(b[8:40]), bool(b[56]), u(40) / 1e9, u(48) / 1e6, b58(b[57:89]),
            struct.unpack_from("<q", b, 89)[0], v_sol, u(105) / 1e6, u(113) / 1e9,
            u(169) / 1e9, u(217) / 1e9, b58(b[177:209])]


class Writer:
    def __init__(self, folder):
        self.folder = folder; os.makedirs(folder, exist_ok=True)
        self.hour = None; self.f = None
        self.log = open(os.path.join(folder, "recorder_log.txt"), "a", buffering=1)

    def write(self, row):
        h = datetime.now(timezone.utc).strftime("%Y%m%d_%H")
        if h != self.hour:
            if self.f: self.f.close()
            self.f = gzip.open(os.path.join(self.folder, f"pump_{h}.jsonl.gz"), "at", compresslevel=5)
            self.hour = h
        self.f.write(json.dumps(row, separators=(",", ":")) + "\n")

    def note(self, msg):
        line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
        print(line, flush=True); self.log.write(line + "\n")

    def close(self):
        if self.f: self.f.close()


from collections import OrderedDict

class Shared:
    def __init__(self, w):
        self.w = w; self.seen = OrderedDict(); self.trades = 0; self.tx = 0; self.dups = 0; self.last_report = time.time()

    def handle(self, raw, now):
        res = json.loads(raw).get("params", {}).get("result", {})
        val = res.get("value", {})
        sig = val.get("signature")
        if not sig or val.get("err"): return
        if sig in self.seen: self.dups += 1; return
        self.seen[sig] = None
        if len(self.seen) > 300_000: self.seen.popitem(last=False)
        self.tx += 1
        for line in val.get("logs", []):
            if not line.startswith("Program data: "): continue
            try: b = base64.b64decode(line[14:])
            except Exception: continue
            t = decode_trade(b)
            if t:
                self.w.write([int(now * 1000), res["context"]["slot"], sig] + t); self.trades += 1
        if now - self.last_report >= 60:
            self.w.note(f"last 60s: {self.tx} tx, {self.trades} trades recorded ({self.dups} duplicates dropped)")
            self.tx = self.trades = self.dups = 0; self.last_report = now


async def worker(name, rpc, sh, stop):
    w = sh.w; last_msg = None; backoff = 1
    while not stop.is_set():
        try:
            async with websockets.connect(rpc, open_timeout=20, max_size=2**25, ping_interval=20, ping_timeout=30) as ws:
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
                                          "params": [{"mentions": [PUMP_PROGRAM]}, {"commitment": "confirmed"}]}))
                await ws.recv()
                if last_msg: w.note(f"[{name}] reconnected after {time.time() - last_msg:.1f}s")
                backoff = 1
                while not stop.is_set():
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=30)
                    except asyncio.TimeoutError:
                        w.note(f"[{name}] no data for 30s, reconnecting"); break
                    now = time.time(); last_msg = now
                    sh.handle(raw, now)
        except Exception as e:
            w.note(f"[{name}] connection dropped ({type(e).__name__}); retry in {backoff}s")
            await asyncio.sleep(backoff); backoff = min(backoff * 2, 30)


async def run(rpcs, folder, n):
    w = Writer(folder); stop = asyncio.Event(); sh = Shared(w)
    loop = asyncio.get_running_loop()
    for s in (signal.SIGINT, signal.SIGTERM):
        try: loop.add_signal_handler(s, stop.set)
        except NotImplementedError: pass
    w.note(f"start sources={[r.split('?')[0] for r in rpcs]} connections_each={n}")
    tasks = []
    for r in rpcs:
        host = r.split("//")[-1].split("/")[0].split("?")[0]
        for i in range(n):
            tasks.append(asyncio.create_task(worker(f"{host}#{i+1}", r, sh, stop)))
            await asyncio.sleep(3)      # stagger so reconnects rarely coincide
    await stop.wait()
    for t in tasks: t.cancel()
    w.note("stopped"); w.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rpc", default="wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com",
                    help="comma-separated Solana websocket URLs; all are recorded in parallel and duplicates removed")
    ap.add_argument("--out", default="pump_data")
    ap.add_argument("--connections", type=int, default=1, help="connections per source")
    a = ap.parse_args()
    asyncio.run(run([u.strip() for u in a.rpc.split(",") if u.strip()], a.out, a.connections))
