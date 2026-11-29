#!/usr/bin/env python3
"""
validate_blocks.py (v2, 29 Nov) — check the recorder's event completeness against canonical Solana blocks.

For a sample of slots (random slots inside the recorded period, plus slots around every reconnect in
recorder_log.txt) it downloads the full block from the free public RPC, finds every successful pump.fun
TradeEvent in it (from the program's self-CPI instruction data, which is never truncated, and from the
"Program data:" log lines the recorder actually reads), and checks which of them are in the recording.

Read-only on your recordings. Usage (in the folder that holds pump_data/):
    python3 validate_blocks.py                # 40 random slots + reconnect slots, up to 120 blocks
    python3 validate_blocks.py pump_data 60 200
    python3 validate_blocks.py pump_data 60 200 20261129 with_backfill   # include backfill/ rows
Writes validation_report.json next to the data.

v2 (referee review 29 Nov): events are matched one by one on (signature, mint, side, SOL lamports, token amount,
wallet), not counted per signature; 95% intervals resample whole blocks (random stratum) and whole outage windows
(reconnect stratum) instead of treating events as independent; reconnect windows are sampled uniformly across the
whole recording and reported per source. v1 is kept as validate_blocks_v1.py.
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


def sig0(tx): return tx["transaction"]["signatures"][0]


def b58enc(b):
    n = int.from_bytes(b, "big"); out = ""
    while n: n, r = divmod(n, 58); out = B58[r] + out
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + out


def ident(sig, b):
    u = lambda o: struct.unpack_from("<Q", b, o)[0]
    return (sig, b58enc(b[8:40]), bool(b[56]), u(40), u(48), b58enc(b[57:89]))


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
        ids = [ident(sig0(tx), b) for b in cpi if vsol_of(b) > 0]
        logs = []
        for l in meta.get("logMessages") or []:
            if l.startswith("Program data: "):
                try: logs.append(base64.b64decode(l[14:]))
                except ValueError: pass          # malformed or truncated log line
        logs = [b for b in logs if b[:8] == TE]
        trunc = any("Log truncated" in l for l in meta.get("logMessages") or [])
        sig = sig0(tx)
        n_cpi = sum(vsol_of(b) > 0 for b in cpi); n_log = sum(vsol_of(b) > 0 for b in logs)
        if n_cpi or n_log:
            out.append(dict(sig=sig, pos=pos, n_cpi=n_cpi, n_log=n_log, trunc=trunc, ids=ids))
    return dict(slot=slot, block_time=blk.get("blockTime"), n_tx=len(blk["transactions"]), events=out)


def load_recording(folder, with_backfill=False):
    per_sig = {}; slot_recv = {}; sig_recv = {}; ids = {}
    files = sorted(f for f in glob.glob(os.path.join(folder, "pump_*.jsonl.gz")) if "repaired" not in f)
    if with_backfill: files += sorted(glob.glob(os.path.join(folder, "backfill", "*.jsonl.gz")))
    for f in files:
        try:
            with gzip.open(f, "rt") as fh:
                for line in fh:
                    try: r = json.loads(line)
                    except ValueError: continue
                    sig = r[2]; per_sig[sig] = per_sig.get(sig, 0) + 1
                    key = (sig, r[3], bool(r[4]), round(r[5] * 1e9), round(r[6] * 1e6), r[7]); ids[key] = ids.get(key, 0) + 1
                    if r[0] >= 0: sig_recv.setdefault(sig, r[0])
                    s = r[1]; a = slot_recv.get(s)
                    if r[0] >= 0 and (a is None or r[0] < a): slot_recv[s] = r[0]
        except (EOFError, OSError):
            pass   # file still being written: everything readable so far is used
    return per_sig, slot_recv, sig_recv, files, ids


def reconnect_windows(folder):
    """(start_ms, end_ms) around each drop/timeout -> reconnect in recorder_log.txt"""
    p = os.path.join(folder, "recorder_log.txt"); wins = []
    if not os.path.exists(p): return wins
    pat = re.compile(r"^(\S+) (?:\[([^\]#]+)[^\]]*\] )?.*reconnected after ([0-9.]+)s")
    for line in open(p, errors="replace"):
        m = pat.match(line)
        if m:
            t = datetime.fromisoformat(m.group(1)).timestamp(); gap = float(m.group(3))
            wins.append((int((t - gap - 5) * 1000), int((t + 5) * 1000), m.group(2) or "unknown"))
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
    wb = len(sys.argv) > 5 and sys.argv[5] == "with_backfill"
    per_sig, slot_recv, sig_recv, files, rec_ids = load_recording(folder, wb)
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
    wins = reconnect_windows(folder); budget = max(0, cap - len(rnd))
    win_of = {}; rec = []
    chosen = random.sample(range(len(wins)), min(len(wins), budget))   # windows uniformly across the recording
    for wi in chosen:
        a, b, host = wins[wi]; s0, s1 = slot_at(a), slot_at(b)
        if s1 <= s0: s1 = s0 + 30
        sl = random.randint(s0, s1)
        if sl in win_of or sl in rnd: continue
        win_of[sl] = (wi, host); rec.append(sl)
    rec.sort()
    print(f"sampling {len(rnd)} random slots + {len(rec)} slots near {len(wins)} reconnects (public RPC, ~2-4 s per block)")
    res = {"random": [], "reconnect": []}; unavailable = {}
    for kind, ss in (("random", rnd), ("reconnect", rec)):
        for i, s in enumerate(ss):
            b = block_events(s)
            if b is None:                       # skipped slot or RPC no longer serves it: counted, not hidden
                unavailable[kind] = unavailable.get(kind, 0) + 1; continue
            b["window"] = win_of.get(s)
            for e in b["events"]:
                e["recorded"] = per_sig.get(e["sig"], 0)
                need = {}
                for k in e["ids"]: need[k] = need.get(k, 0) + 1
                e["matched"] = sum(min(c, rec_ids.get(k, 0)) for k, c in need.items())
                e["recv_ms"] = sig_recv.get(e["sig"])
                e["ids"] = [list(k) for k in e["ids"]]
            res[kind].append(b)
            if (i + 1) % 10 == 0: print(f"  {kind}: {i + 1}/{len(ss)} blocks", flush=True)
            time.sleep(0.3)
    rep = {}
    for kind, bl in res.items():
        ev = [e for b in bl for e in b["events"]]
        canon = sum(e["n_cpi"] for e in ev); logvis = sum(e["n_log"] for e in ev)
        got = sum(e["matched"] for e in ev)
        def boot(units):
            rng = random.Random(7); vals = []
            if len(units) < 2: return (None, None)
            for _ in range(2000):
                pick = [units[rng.randrange(len(units))] for _ in units]
                c = sum(u[1] for u in pick); vals.append(sum(u[0] for u in pick) / c if c else 0)
            vals.sort(); return (round(vals[50], 4), round(vals[1949], 4))
        per_block = [(sum(e["matched"] for e in b["events"]), sum(e["n_cpi"] for e in b["events"])) for b in bl]
        per_win = {}
        for b in bl:
            w = (b.get("window") or [None])[0]
            a = per_win.setdefault(w, [0, 0]); a[0] += sum(e["matched"] for e in b["events"]); a[1] += sum(e["n_cpi"] for e in b["events"])
        by_host = {}
        for b in bl:
            hst = (b.get("window") or [None, "none"])[1]; a = by_host.setdefault(hst, [0, 0])
            a[0] += sum(e["matched"] for e in b["events"]); a[1] += sum(e["n_cpi"] for e in b["events"])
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
        rep[kind] = dict(blocks=len(bl), sampled_slots_without_block=unavailable.get(kind, 0), pump_txs=len(ev), canonical_events=canon, events_in_logs=logvis,
                         log_truncated_txs=sum(e["trunc"] for e in ev), recorded_events=got,
                         completeness=round(got / canon, 4) if canon else None,
                         ci95_block_bootstrap=boot(per_block),
                         ci95_window_bootstrap=boot([tuple(v) for v in per_win.values()]) if kind == "reconnect" else None,
                         ci95_wilson_events_independent=wilson(got, canon),
                         blocks_missed=sum(1 for m, c in per_block if c and m < c),
                         block_miss_rate_upper95=round(min(1.0, 3 / len(bl)), 4) if bl and all(m == c for m, c in per_block) else None,
                         by_source={h: dict(events=v[1], matched=v[0]) for h, v in by_host.items()} if kind == "reconnect" else None,
                         signature_present_but_event_unmatched=sum(min(e["recorded"], e["n_cpi"]) - e["matched"] for e in ev if e["recorded"]),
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
