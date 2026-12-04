#!/usr/bin/env python3
"""
backfill_blocks.py — fill recorder gaps from canonical blocks (free public RPC). Prototype, 29 Nov 2026.

Finds runs of slots with no recorded trade longer than GAP blocks (the signature of a websocket outage), downloads
those blocks with getBlock, decodes every successful pump.fun TradeEvent from the program's self-CPI data (never
truncated) and writes them to <folder>/backfill/pump_backfill_<from>_<to>.jsonl.gz in the recorder's row format,
with recv_ms = -1 and a 16th field "B". Raw recorder files are never touched. Events already recorded are skipped.

Free public RPC sustains about 1.7 blocks/s for one client, the chain makes about 4.6/s: backfill can close
outage gaps but cannot replace the live feed.

Usage: python3 backfill_blocks.py [folder=pump_data] [gap_blocks=3] [max_blocks=2000]
"""
import glob, gzip, json, os, struct, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "validation"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate_blocks import rpc, b58dec, PUMP, TE, CPI, vsol_of     # noqa: E402
from pump_recorder_v2 import decode_trade                               # noqa: E402


def recorded(folder):
    slots = set(); ids = set()
    for f in glob.glob(os.path.join(folder, "pump_*.jsonl.gz")) + glob.glob(os.path.join(folder, "backfill", "*.jsonl.gz")):
        try:
            with gzip.open(f, "rt") as fh:
                for line in fh:
                    try: r = json.loads(line)
                    except ValueError: continue
                    slots.add(r[1]); ids.add((r[2], r[3], bool(r[4]), round(r[5] * 1e9), round(r[6] * 1e6), r[7]))
        except (EOFError, OSError):
            pass
    return slots, ids


def block_rows(slot):
    blk = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full", "rewards": False,
                                  "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}])
    if blk is None: return []
    rows = []
    for tx in blk["transactions"]:
        meta = tx["meta"]
        if meta is None or meta.get("err") is not None: continue
        keys = tx["transaction"]["message"]["accountKeys"] + meta.get("loadedAddresses", {}).get("writable", []) + \
               meta.get("loadedAddresses", {}).get("readonly", [])
        if PUMP not in keys: continue
        pi = keys.index(PUMP); sig = tx["transaction"]["signatures"][0]
        for g in meta.get("innerInstructions") or []:
            for ix in g["instructions"]:
                if ix["programIdIndex"] != pi: continue
                d = b58dec(ix["data"])
                if d[:8] == CPI and d[8:16] == TE:
                    t = decode_trade(d[8:])
                    if t: rows.append([-1, slot, sig] + t + ["B"])
    return rows


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "pump_data"
    gap = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    cap = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    slots, ids = recorded(folder)
    s = sorted(slots); todo = []
    for a, b in zip(s, s[1:]):
        if b - a > gap: todo += range(a + 1, b)
    print(f"{len(s):,} recorded slots, {len(todo):,} slots inside gaps > {gap} blocks; fetching up to {cap}")
    todo = todo[:cap]
    if not todo: return
    os.makedirs(os.path.join(folder, "backfill"), exist_ok=True)
    out = os.path.join(folder, "backfill", f"pump_backfill_{todo[0]}_{todo[-1]}.jsonl.gz")
    n_new = n_dup = 0; t0 = time.time()
    with gzip.open(out, "wt") as fh:
        for i, sl in enumerate(todo):
            for r in block_rows(sl):
                key = (r[2], r[3], bool(r[4]), round(r[5] * 1e9), round(r[6] * 1e6), r[7])
                if key in ids: n_dup += 1; continue
                ids.add(key); fh.write(json.dumps(r, separators=(",", ":")) + "\n"); n_new += 1
            if (i + 1) % 100 == 0: print(f"  {i + 1}/{len(todo)} blocks, {n_new} trades added, {(i + 1) / (time.time() - t0):.2f} blocks/s", flush=True)
    print(f"done: {n_new} trades added, {n_dup} already recorded, {len(todo)} blocks in {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
