"""
blocks.py: read canonical Solana blocks and extract the same rows the live recorder writes.

Source of truth: the self-CPI event data of pump.fun and PumpSwap inside each successful transaction
(never truncated, unlike logs), and the error field of failed transactions that touch either program.
Shared by backfill_blocks.py and validate_blocks.py so both read blocks the same way.
"""
import json, os, time, urllib.error, urllib.request
import events as E

RPC = os.environ.get("SOLANA_RPC_HTTP", "https://api.mainnet-beta.solana.com")


def call(method, params, tries=6):
    """-> (status, result). status: ok | skipped | unavailable | error"""
    last = "error"
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                         {"Content-Type": "application/json"})
            j = json.load(urllib.request.urlopen(req, timeout=120))
            if "error" not in j: return "ok", j["result"]
            code = j["error"].get("code")
            if code == -32007: return "skipped", None             # slot skipped, or missing due to ledger jump
            if code == -32009: return "unavailable", None         # missing in long-term storage
            last = "unavailable" if code == -32004 else "error"   # -32004: block not available (yet)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError, ValueError, OSError):
            last = "error"
        time.sleep(2 * (i + 1))
    return last, None


def produced(lo, hi):
    """Slots in [lo, hi] that produced a block (finalized). None on failure."""
    out = []
    while lo <= hi:
        top = min(lo + 499_999, hi)
        st, res = call("getBlocks", [lo, top, {"commitment": "finalized"}])
        if st != "ok": return None
        out += res; lo = top + 1
    return out


def block_rows(slot):
    """-> (status, block_time, rows). Rows carry s, g, n like the live recorder, plus pos (tx position in block)."""
    st, blk = call("getBlock", [slot, {"encoding": "json", "transactionDetails": "full", "rewards": False,
                                       "maxSupportedTransactionVersion": 1, "commitment": "finalized"}])
    if st != "ok": return st, None, []
    rows = []
    for pos, tx in enumerate(blk["transactions"]):
        meta = tx.get("meta")
        if meta is None: continue
        la = meta.get("loadedAddresses") or {}
        keys = tx["transaction"]["message"]["accountKeys"] + la.get("writable", []) + la.get("readonly", [])
        if E.PUMP not in keys and E.AMM not in keys: continue
        sig = tx["transaction"]["signatures"][0]
        if meta.get("err") is not None:
            progs = "".join(sorted(k for p, k in ((E.PUMP, "c"), (E.AMM, "a")) if p in keys))
            rows.append(dict(s=slot, g=sig, k="fail", err=meta["err"], p=progs, pos=pos)); continue
        n = 0
        for g in meta.get("innerInstructions") or []:
            for ix in g["instructions"]:
                if keys[ix["programIdIndex"]] not in (E.PUMP, E.AMM): continue
                d = E.b58dec(ix["data"])
                if d[:8] != E.CPI_TAG: continue
                row = E.decode(d[8:])
                if row is None: continue
                rows.append(dict(s=slot, g=sig, n=n, pos=pos, **row)); n += 1
    return "ok", blk.get("blockTime"), rows


def ident(row):
    """Identity of a row for matching live and canonical data (ignores receive time, ordinal and position)."""
    if row["k"] == "fail": return ("fail", row["g"])
    return E.identity(row, row["g"])
