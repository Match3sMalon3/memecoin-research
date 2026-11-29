#!/usr/bin/env python3
"""
repair_gaps.py — fill the trades the live feed missed, straight from the chain.

The live log feed is best-effort and drops some notifications. Every pump.fun
trade records the curve's reserves after the trade, so a gap shows up as a
mismatch between one recorded trade and the next on the same token. For each
gap, this script asks a Solana RPC for the token's transactions between the two
recorded trades, decodes the missing trades from their logs, and writes them to
a separate "...repaired.jsonl.gz" file next to the original (raw files are never
changed). check_coverage.py reads both.

Run (on finished hours; safe to re-run, it skips hours already repaired):
    pip3 install solders
    python3 repair_gaps.py                 # all finished hours in ./pump_data
    python3 repair_gaps.py pump_data 2     # only hours older than 2h, default 1
Uses the free public RPC by default, at a polite ~4 requests per second.
"""
import base64, collections, glob, gzip, hashlib, json, os, struct, sys, time
from datetime import datetime, timezone

import requests
from solders.pubkey import Pubkey

RPC = os.environ.get("SOLANA_RPC", "https://api.mainnet-beta.solana.com")
PUMP = Pubkey.from_string("6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P")
TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
GAP = 0.25          # seconds between RPC calls (~4/s)
S = requests.Session()


def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n:
        n, r = divmod(n, 58); s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def decode_trade(b):  # identical to pump_recorder.py
    if len(b) < 225 or b[:8] != TRADE_EVENT: return None
    u = lambda o: struct.unpack_from("<Q", b, o)[0]
    v_sol = u(97) / 1e9
    if v_sol <= 0: return None
    return [b58(b[8:40]), bool(b[56]), u(40) / 1e9, u(48) / 1e6, b58(b[57:89]),
            struct.unpack_from("<q", b, 89)[0], v_sol, u(105) / 1e6, u(113) / 1e9,
            u(169) / 1e9, u(217) / 1e9, b58(b[177:209])]


def rpc(method, params):
    for k in range(8):
        time.sleep(GAP)
        try:
            r = S.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=30)
            if r.status_code == 429: time.sleep(2 + 2 * k); continue
            j = r.json()
            if "error" in j: time.sleep(2 + 2 * k); continue
            return j["result"]
        except Exception:
            time.sleep(2 + 2 * k)
    return None


# Chain on the token side of the curve (same units for every trade type).
after = lambda r: round(r[10] * 1e6)
def before(r):
    t = round(r[6] * 1e6)
    return after(r) + t if r[4] else after(r) - t


def load(path):
    rows = []
    try:
        for line in gzip.open(path, "rt"):
            try: rows.append(json.loads(line))
            except ValueError: pass
    except (EOFError, OSError): pass
    return rows


def repair_hour(path):
    out = path.replace(".jsonl.gz", ".repaired.jsonl.gz")
    if os.path.exists(out): return None
    rows = load(path)
    known = {(r[2], r[3], r[5], r[6]) for r in rows}
    by = collections.defaultdict(list)
    for r in rows: by[r[3]].append(r)
    gaps = []
    for mint, v in by.items():
        v.sort(key=lambda r: (r[1], r[0])); states = {after(r) for r in v}
        for a, b in zip(v, v[1:]):
            if before(b) != after(a) and before(b) not in states:
                gaps.append((mint, a, b))
    added, fetched, t0 = [], set(), time.time()
    recorded_sigs = {r[2] for r in rows}
    by_gap_mint = collections.defaultdict(list)
    for mint, a, b in gaps: by_gap_mint[mint].append((a[1], b[1]))
    for i, (mint, windows) in enumerate(by_gap_mint.items()):
        curve, _ = Pubkey.find_program_address([b"bonding-curve", bytes(Pubkey.from_string(mint))], PUMP)
        # One history lookup per token (newest first, up to 1000). Paging further back is
        # unreliable on the public endpoint, so very busy tokens may stay partly unrepaired.
        sigs = rpc("getSignaturesForAddress", [str(curve), {"limit": 1000}]) or []
        for x in sigs:
            if not any(s0 <= x["slot"] <= s1 for s0, s1 in windows): continue
            if x["err"] is not None or x["signature"] in fetched or x["signature"] in recorded_sigs: continue
            fetched.add(x["signature"])
            tx = rpc("getTransaction", [x["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 0}])
            if not tx: continue
            for line in tx["meta"].get("logMessages") or []:
                if not line.startswith("Program data: "): continue
                try: t = decode_trade(base64.b64decode(line[14:]))
                except Exception: continue
                if t and (x["signature"], t[0], t[2], t[3]) not in known:
                    known.add((x["signature"], t[0], t[2], t[3]))
                    added.append([int((tx.get("blockTime") or 0) * 1000), tx["slot"], x["signature"]] + t + [1])
        if (i + 1) % 100 == 0:
            print(f"  {os.path.basename(path)}: {i + 1}/{len(by_gap_mint)} tokens, {len(added)} trades recovered, {time.time() - t0:.0f}s", flush=True)
    with gzip.open(out + ".tmp", "wt") as f:
        for r in added: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    os.replace(out + ".tmp", out)
    return len(gaps), len(added)


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else "pump_data"
    min_age_h = float(sys.argv[2]) if len(sys.argv) > 2 else 1
    now = datetime.now(timezone.utc)
    for path in sorted(glob.glob(f"{folder}/pump_*_??.jsonl.gz")):
        stamp = datetime.strptime(os.path.basename(path)[5:16], "%Y%m%d_%H").replace(tzinfo=timezone.utc)
        if (now - stamp).total_seconds() < (min_age_h + 1) * 3600: continue   # hour not finished yet
        res = repair_hour(path)
        if res: print(f"{os.path.basename(path)}: {res[0]} gaps, {res[1]} trades recovered", flush=True)
    print("done")
