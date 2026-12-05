#!/usr/bin/env python3
"""
backfill_blocks.py v2 (29 Nov 2026) — canonical-block recovery for recorder data. Addresses referee finding D13.
v0 prototype kept as backfill_blocks_v0.py.

What it does
- Works slot by slot over a range, so it also covers partial blocks, short gaps and the edges of the recording.
  Modes:  gaps  = every slot with no recorded trade (default --gap 1; a 1-slot whole-block miss was found
                  that --gap 3 skips). Cheap: ~6% of slots in a good recording; every canonical block
                  sampled so far had pump.fun events, so an empty slot in the live data is a miss or a skip.
          all   = every slot in the range (complete; ~1.7 blocks/s on the free RPC vs ~4.6 produced)
- Asks the RPC which slots actually produced blocks (getBlocks), so a skipped slot is recorded as
  'skipped' (confirmed empty), never confused with an RPC failure. getBlock outcomes are kept apart:
  'ok' (block read, n events), 'unavailable' (node no longer has it, -32009 / -32004 after retries),
  'error' (other failure after retries). Only 'ok' and 'skipped' count as done.
- Keeps canonical order and multiplicity: every TradeEvent is written with its transaction position in the
  block, inner-instruction group, position inside the group, and its ordinal within the transaction.
  Events are never dropped as duplicates here; each row says whether the live recording already has it.
- Resumable and idempotent: per-slot results go to backfill/slots.jsonl; a rerun skips slots already
  'ok'/'skipped' and retries the rest. Event rows go to new chunk files written atomically (tmp + rename).
- Raw recorder files are only read. backfill/MANIFEST.jsonl lists every chunk with sha256, rows and slots.

Row format (recorder's 15 fields, then provenance):
  [recv_ms=-1, slot, signature, mint, is_buy, sol, tokens, user, block_ts, v_sol, v_tokens, real_sol,
   protocol_fee_sol, creator_fee_sol, creator, "B", block_time, tx_pos, ix_group, ix_pos, event_ordinal,
   live_copy (true if the same event identity is in the live recording)]

Usage: python3 backfill_blocks.py FOLDER [--mode gaps|all] [--gap 3] [--from SLOT] [--to SLOT] [--max N] [--chunk 500]
"""
import argparse, glob, gzip, hashlib, json, os, struct, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pump_recorder_v2 import decode_trade, TRADE_EVENT   # noqa: E402

VERSION = "backfill_blocks v2 2026-11-29"
RPC = "https://api.mainnet-beta.solana.com"
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
CPI = bytes.fromhex("e445a52e51cb9a1d")
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58dec(s):
    n = 0
    for c in s: n = n * 58 + B58.index(c)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\0" * (len(s) - len(s.lstrip("1"))) + b


def call(method, params, tries=6):
    """-> (status, result). status: ok | skipped | unavailable | error"""
    last = "error"
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                         {"Content-Type": "application/json"})
            j = json.load(urllib.request.urlopen(req, timeout=90))
            if "error" not in j: return "ok", j["result"]
            code = j["error"].get("code")
            if code == -32007: return "skipped", None             # slot skipped, or missing due to ledger jump
            if code == -32009: return "unavailable", None         # missing in long-term storage
            last = "unavailable" if code == -32004 else "error"   # -32004: block not available yet / now
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
            last = "error"
        time.sleep(2 * (i + 1))
    return last, None


def live_identities(folder):
    slots = set(); ids = set()
    for f in glob.glob(os.path.join(folder, "pump_*.jsonl.gz")):
        try:
            with gzip.open(f, "rt") as fh:
                for line in fh:
                    try: r = json.loads(line)
                    except ValueError: continue
                    slots.add(r[1]); ids.add((r[2], r[3], bool(r[4]), round(r[5] * 1e9), round(r[6] * 1e6), r[7]))
        except (EOFError, OSError):
            pass          # hour still being written: what is readable is used
    return slots, ids


def read_block(slot, ids):
    st, blk = call("getBlock", [slot, {"encoding": "json", "transactionDetails": "full", "rewards": False,
                                       "maxSupportedTransactionVersion": 1, "commitment": "finalized"}])
    if st != "ok": return st, None, []
    rows = []
    for pos, tx in enumerate(blk["transactions"]):
        meta = tx["meta"]
        if meta is None or meta.get("err") is not None: continue
        keys = tx["transaction"]["message"]["accountKeys"] + meta.get("loadedAddresses", {}).get("writable", []) + \
               meta.get("loadedAddresses", {}).get("readonly", [])
        if PUMP not in keys: continue
        pi = keys.index(PUMP); sig = tx["transaction"]["signatures"][0]; ordinal = 0
        for g in meta.get("innerInstructions") or []:
            for k, ix in enumerate(g["instructions"]):
                if ix["programIdIndex"] != pi: continue
                d = b58dec(ix["data"])
                if d[:8] != CPI or d[8:16] != TRADE_EVENT: continue
                t = decode_trade(d[8:])
                if t is None: continue                          # non-SOL curve, as the live recorder
                key = (sig, t[0], bool(t[1]), round(t[2] * 1e9), round(t[3] * 1e6), t[4])
                rows.append([-1, slot, sig] + t + ["B", blk.get("blockTime"), pos, g["index"], k, ordinal, key in ids])
                ordinal += 1
    return "ok", blk.get("blockTime"), rows


def write_chunk(folder, rows, slots_done):
    lo, hi = min(slots_done), max(slots_done)
    name = f"pump_backfill_{lo}_{hi}_{int(time.time())}.jsonl.gz"
    path = os.path.join(folder, "backfill", name); tmp = path + ".tmp"
    with gzip.open(tmp, "wt") as fh:
        for r in rows: fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    os.replace(tmp, path)
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()
    with open(os.path.join(folder, "backfill", "MANIFEST.jsonl"), "a") as m:
        m.write(json.dumps(dict(file=name, sha256=h, rows=len(rows), slot_from=lo, slot_to=hi, slots=len(slots_done),
                                tool=VERSION, written=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("--mode", choices=["gaps", "all"], default="gaps")
    ap.add_argument("--gap", type=int, default=1); ap.add_argument("--from", dest="lo", type=int)
    ap.add_argument("--to", dest="hi", type=int); ap.add_argument("--max", type=int, default=10**9)
    ap.add_argument("--chunk", type=int, default=500)
    a = ap.parse_args()
    bf = os.path.join(a.folder, "backfill"); os.makedirs(bf, exist_ok=True)
    slots_live, ids = live_identities(a.folder)
    if not slots_live and (a.lo is None or a.hi is None): sys.exit("no recording found; give --from/--to")
    lo = a.lo if a.lo is not None else min(slots_live); hi = a.hi if a.hi is not None else max(slots_live)
    done = {}
    sp = os.path.join(bf, "slots.jsonl")
    if os.path.exists(sp):
        for line in open(sp):
            try: r = json.loads(line); done[r["slot"]] = r["status"]
            except ValueError: pass
    if a.mode == "all":
        cand = range(lo, hi + 1)
    else:
        s = sorted(x for x in slots_live if lo <= x <= hi); cand = []
        edges = [lo - 1] + s + [hi + 1]
        for p, q in zip(edges, edges[1:]):
            if q - p > a.gap or p == lo - 1 or q == hi + 1: cand += range(p + 1, q)   # gaps, plus both edges
    todo = [x for x in cand if done.get(x) not in ("ok", "skipped")][:a.max]
    print(f"{VERSION}: mode={a.mode} range {lo}..{hi}, {len(todo):,} slots to do ({len(done):,} in slots.jsonl)")
    if not todo: return
    # which of these slots produced blocks? (confirmed skips need no getBlock)
    produced = set(); i = 0
    while i < len(todo):
        a0, a1 = todo[i], min(todo[i] + 499_999, todo[-1])
        st, res = call("getBlocks", [a0, a1, {"commitment": "finalized"}])
        if st != "ok": sys.exit(f"getBlocks {a0}..{a1} failed ({st}); nothing written, rerun later")
        produced |= set(res); i = next((k for k in range(i, len(todo)) if todo[k] > a1), len(todo))
    log = open(sp, "a"); rows = []; chunk_slots = []; pending = []; t0 = time.time(); counts = {}
    for n, slot in enumerate(todo, 1):
        if slot not in produced:
            st, bt, r = "skipped", None, []
        else:
            st, bt, r = read_block(slot, ids)
        counts[st] = counts.get(st, 0) + 1
        entry = json.dumps(dict(slot=slot, status=st, events=len(r), new_events=sum(1 for x in r if not x[-1]))) + "\n"
        if st == "ok":                       # logged as done only after its rows are safely on disk
            rows += r; chunk_slots.append(slot); pending.append(entry)
        else:
            log.write(entry)
        if len(chunk_slots) >= a.chunk:
            write_chunk(a.folder, rows, chunk_slots); log.writelines(pending); log.flush()
            rows = []; chunk_slots = []; pending = []
        if n % 200 == 0:
            print(f"  {n:,}/{len(todo):,} slots  {counts}  {n / (time.time() - t0):.2f} slots/s", flush=True)
    if chunk_slots: write_chunk(a.folder, rows, chunk_slots); log.writelines(pending)
    log.flush()
    print(f"done: {counts}. Rerun the same command to retry 'unavailable'/'error' slots.")


if __name__ == "__main__":
    main()
