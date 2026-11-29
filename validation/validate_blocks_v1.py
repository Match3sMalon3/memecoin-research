#!/usr/bin/env python3
"""
validate_blocks.py — check the recorder's event completeness against canonical Solana blocks.

For a sample of slots (random slots inside the recorded period, plus slots around every reconnect in
recorder_log.txt) it downloads the full block from the free public RPC, finds every successful pump.fun
TradeEvent in it (from the program's self-CPI instruction data, which is never truncated, and from the
"Program data:" log lines the recorder actually reads), and checks which of them are in the recording.

Read-only on your recordings. Usage (in the folder that holds pump_data/):
    python3 validate_blocks.py                # 40 random slots + reconnect slots, up to 120 blocks
    python3 validate_blocks.py pump_data 60 200
Writes validation_report.json next to the data.
"""
import base64, glob, gzip, json, os, random, re, struct, sys, time, urllib.request, urllib.error, bisect, hashlib
from datetime import datetime, timezone

RPC = "https://api.mainnet-beta.solana.com"
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
TE = hashlib.sha256(b"event:TradeEvent").digest()[:8]
CPI = bytes.fromhex("e445a52e51cb9a1d")      # Anchor emit_cpi instruction tag
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58dec(s):
    n = 0
    for c in s: n = n * 58 + B58.index(c)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\0" * (len(s) - len(s.lstrip("1"))) + b


def rpc(method, params):
    for i in range(8):
        try:
            req = urllib.request.Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                         {"Content-Type": "application/json"})
            j = json.load(urllib.request.urlopen(req, timeout=90))
            if "error" in j:
                if j["error"].get("code") in (-32004, -32007, -32009):   # slot skipped / not available
                    return None
                time.sleep(2 * (i + 1)); continue
            return j["result"]
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{method} failed")


def vsol_of(b):
    return struct.unpack_from("<Q", b, 97)[0]


def block_events(slot):
    blk = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full", "rewards": False,
                                  "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}])
    if blk is None: return None
    out = []
    for pos, tx in enumerate(blk["transactions"]):
        meta = tx["meta"]
        if meta is None or meta.get("err") is not None: continue
        msg = tx["transaction"]["message"]
        keys = msg["accountKeys"] + meta.get("loadedAddresses", {}).get("writable", []) + meta.get("loadedAddresses", {}).get("readonly", [])
        if PUMP not in keys: continue
        pi = keys.index(PUMP)
        cpi = []
        for g in meta.get("innerInstructions") or []:
            for ix in g["instructions"]:
                if ix["programIdIndex"] == pi:
                    d = b58dec(ix["data"])
                    if d[:8] == CPI and d[8:16] == TE and len(d) >= 8 + 225: cpi.append(d[8:])
        logs = [base64.b64decode(l[14:]) for l in meta.get("logMessages") or [] if l.startswith("Program data: ")]
        logs = [b for b in logs if b[:8] == TE]
        trunc = any("Log truncated" in l for l in meta.get("logMessages") or [])
        sig = tx["transaction"]["signatures"][0]
        n_cpi = sum(vsol_of(b) > 0 for b in cpi); n_log = sum(vsol_of(b) > 0 for b in logs)
        if n_cpi or n_log:
            out.append(dict(sig=sig, pos=pos, n_cpi=n_cpi, n_log=n_log, trunc=trunc))
    return dict(slot=slot, block_time=blk.get("blockTime"), n_tx=len(blk["transactions"]), events=out)


def load_recording(folder):
    per_sig = {}; slot_recv = {}; sig_recv = {}
    files = sorted(f for f in glob.glob(os.path.join(folder, "pump_*.jsonl.gz")) if "repaired" not in f)
    for f in files:
        try:
            with gzip.open(f, "rt") as fh:
                for line in fh:
                    try: r = json.loads(line)
                    except ValueError: continue
                    sig = r[2]; per_sig[sig] = per_sig.get(sig, 0) + 1
                    sig_recv.setdefault(sig, r[0])
                    s = r[1]; a = slot_recv.get(s)
                    if a is None or r[0] < a: slot_recv[s] = r[0]
        except (EOFError, OSError):
            pass   # file still being written: everything readable so far is used
    return per_sig, slot_recv, sig_recv, files


def reconnect_windows(folder):
    """(start_ms, end_ms) around each drop/timeout -> reconnect in recorder_log.txt"""
    p = os.path.join(folder, "recorder_log.txt"); wins = []
    if not os.path.exists(p): return wins
    pat = re.compile(r"^(\S+) .*reconnected after ([0-9.]+)s")
    for line in open(p, errors="replace"):
        m = pat.match(line)
        if m:
            t = datetime.fromisoformat(m.group(1)).timestamp(); gap = float(m.group(2))
            wins.append((int((t - gap - 5) * 1000), int((t + 5) * 1000)))
    return wins


def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5
    return (round((c - h) / d, 4), round((c + h) / d, 4))


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "pump_data"
    n_rand = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    cap = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    random.seed(int(sys.argv[4]) if len(sys.argv) > 4 else 20261129)
    per_sig, slot_recv, sig_recv, files = load_recording(folder)
    if not slot_recv: sys.exit("no recorded rows found")
    slots = sorted(slot_recv); lo, hi = slots[0], slots[-1]
    times = [slot_recv[s] for s in slots]
    print(f"recording: {len(files)} files, {sum(per_sig.values()):,} rows, slots {lo}..{hi}")
    # time -> slot via recorded receipts (nearest)
    pairs = sorted(zip(times, slots)); ptimes = [p[0] for p in pairs]
    def slot_at(ms):
        i = min(bisect.bisect_left(ptimes, ms), len(pairs) - 1); return pairs[i][1]
    # sample: random slots, and reconnect-adjacent slots (stratified so each reconnect contributes)
    rnd = sorted(random.sample(range(lo + 100, hi - 100), min(n_rand, hi - lo - 200)))
    wins = reconnect_windows(folder); rec = []
    budget = max(0, cap - len(rnd)); per = max(1, budget // max(1, len(wins))) if wins else 0
    for a, b in wins:
        s0, s1 = slot_at(a), slot_at(b)
        if s1 <= s0: s1 = s0 + 30
        rec += random.sample(range(s0, s1 + 1), min(per, s1 - s0 + 1))
    rec = sorted(set(rec) - set(rnd))[:budget]
    print(f"sampling {len(rnd)} random slots + {len(rec)} slots near {len(wins)} reconnects (public RPC, ~2-4 s per block)")
    res = {"random": [], "reconnect": []}
    for kind, ss in (("random", rnd), ("reconnect", rec)):
        for i, s in enumerate(ss):
            b = block_events(s)
            if b is None: continue
            for e in b["events"]:
                e["recorded"] = per_sig.get(e["sig"], 0)
                e["recv_ms"] = sig_recv.get(e["sig"])
            res[kind].append(b)
            if (i + 1) % 10 == 0: print(f"  {kind}: {i + 1}/{len(ss)} blocks", flush=True)
            time.sleep(0.3)
    rep = {}
    for kind, bl in res.items():
        ev = [e for b in bl for e in b["events"]]
        canon = sum(e["n_cpi"] for e in ev); logvis = sum(e["n_log"] for e in ev)
        got = sum(min(e["recorded"], e["n_cpi"]) for e in ev)
        tx_miss = sum(e["n_cpi"] for e in ev if e["recorded"] == 0)
        part = sum(e["n_cpi"] - e["recorded"] for e in ev if 0 < e["recorded"] < e["n_cpi"])
        lat = [e["recv_ms"] / 1000 - b["block_time"] for b in bl for e in b["events"] if e["recv_ms"] and b["block_time"]]
        lat.sort()
        q = lambda p: round(lat[int(p * (len(lat) - 1))], 2) if lat else None
        # ordering: does receipt order match in-block position?
        inv = tot = 0
        for b in bl:
            seq = [(e["recv_ms"], e["pos"]) for e in b["events"] if e["recv_ms"]]
            for i in range(len(seq)):
                for j in range(i + 1, len(seq)):
                    if seq[i][0] != seq[j][0]:
                        tot += 1; inv += (seq[i][0] < seq[j][0]) != (seq[i][1] < seq[j][1])
        rep[kind] = dict(blocks=len(bl), pump_txs=len(ev), canonical_events=canon, events_in_logs=logvis,
                         log_truncated_txs=sum(e["trunc"] for e in ev), recorded_events=got,
                         completeness=round(got / canon, 4) if canon else None, ci95=wilson(got, canon),
                         missing_whole_tx=tx_miss, missing_within_tx=part,
                         blocks_with_any_miss=sum(any(e["recorded"] < e["n_cpi"] for e in b["events"]) for b in bl),
                         receipt_minus_blocktime_s=dict(p10=q(.1), p50=q(.5), p90=q(.9), p99=q(.99), n=len(lat),
                                                       note="block time has 1 s resolution"),
                         receipt_order_vs_block_order_discordant_pairs=round(inv / tot, 4) if tot else None)
    out = dict(folder=folder, generated=datetime.now(timezone.utc).isoformat(timespec="seconds"), recorded_slot_range=[lo, hi],
               reconnects_in_log=len(wins), report=rep)
    json.dump(dict(out, blocks=res), open(os.path.join(folder, "validation_report.json"), "w"))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
