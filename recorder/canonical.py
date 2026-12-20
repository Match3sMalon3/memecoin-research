"""Recover v3-compatible events from a finalized block and preserve their position."""
from collections import Counter

import blocks as B
import events as E
from public_rpc import Unavailable
from venue import event

try:
    import based58

    def b58decode(value):
        return based58.b58decode(value.encode("ascii"))
except ImportError:
    b58decode = E.b58dec


def accounts(tx):
    meta = tx.get("meta")
    if not meta:
        raise Unavailable("transaction metadata missing")
    extra = meta.get("loadedAddresses") or {}
    return (tx["transaction"]["message"]["accountKeys"]
            + extra.get("writable", []) + extra.get("readonly", []))


def block_rows(slot, block, anomalies=None):
    if not block.get("blockhash") or not isinstance(block.get("transactions"), list):
        raise Unavailable(f"invalid block {slot}")
    for pos, tx in enumerate(block["transactions"]):
        keys = accounts(tx)
        if E.PUMP not in keys and E.AMM not in keys:
            continue
        meta = tx["meta"]
        signature = tx["transaction"]["signatures"][0]
        common = dict(s=slot, g=signature, pos=pos)
        if meta["err"] is not None:
            progs = ("a" if E.AMM in keys else "") + ("c" if E.PUMP in keys else "")
            yield dict(common, k="fail", err=meta["err"], p=progs)
            continue
        if meta.get("innerInstructions") is None:
            raise Unavailable(f"inner instructions missing in {slot}")
        ordinal = 0
        for group in meta["innerInstructions"]:
            for ix in group["instructions"]:
                if keys[ix["programIdIndex"]] not in (E.PUMP, E.AMM):
                    continue
                data = b58decode(ix["data"])
                if not data.startswith(E.CPI_TAG):
                    continue
                row = event(data[8:], anomalies)
                if row is not None:
                    yield dict(common, n=ordinal, **row)
                    ordinal += 1


def identity(row):
    if row["k"] in ("c", "a", "fail"):
        return B.ident(row)
    # Do not compare receive times with block positions, or depend on optional fields.
    return (row["k"], row["g"], row.get("mint"), row.get("pool"), row.get("bmint"))


def missing(canonical, live):
    """Subtract a multiset. An identical second trade in a transaction is still a trade."""
    remaining = Counter(live)
    for row in canonical:
        key = identity(row)
        if remaining[key]:
            remaining[key] -= 1
        else:
            yield dict(row, src="B", live=False)
