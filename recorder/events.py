"""
events.py: decode pump.fun (bonding curve) and PumpSwap (AMM) events from their official IDLs.

The IDLs in recorder/idl/ are pump.fun's own (github.com/pump-fun/pump-public-docs). The decoder is driven by the
IDL field lists, so new fields that pump.fun appends are read without code changes, and older, shorter versions of
an event decode up to the last field present (later fields are simply absent).

decode(data) takes the event bytes (discriminator + body), as found in a "Program data:" log line or after the
8-byte Anchor emit_cpi tag in an inner instruction, and returns a normalised row (dict) or None.

Row kinds (field "k"):
  c    curve trade      mint, user, buy, sol (lamports), tok (raw units), vsol, vtok, rsol, fee, cfee, creator,
                         qmint (quote mint; absent in older events = SOL), ts
  a    PumpSwap trade   pool, user, buy, quote (user's quote lamports in or out, after fees), base (raw units),
                         pq, pb (pool reserves after), lpf, pf, cf (lp, protocol, creator fee), ts
  new  token created    mint, creator, user, ts
  mig  curve -> pool    mint, pool, qmint, ts
  pool pool created     pool, bmint (base mint), qmint (quote mint), creator, ts
Amounts are integers in base units, so nothing is lost to floating point.
"""
import json, os, struct

HERE = os.path.dirname(os.path.abspath(__file__))
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
CPI_TAG = bytes.fromhex("e445a52e51cb9a1d")
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n:
        n, r = divmod(n, 58); s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def b58dec(s):
    n = 0
    for ch in s: n = n * 58 + B58.index(ch)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\0" * (len(s) - len(s.lstrip("1"))) + b


class _Short(Exception):
    pass


def _load(name):
    j = json.load(open(os.path.join(HERE, "idl", name)))
    types = {t["name"]: t["type"] for t in j["types"]}
    return {bytes(e["discriminator"]): (e["name"], types[e["name"]]["fields"]) for e in j["events"]}, types


_EVENTS, _TYPES = {}, {}
for _f in ("pump.json", "pump_amm.json"):
    ev, ty = _load(_f); _EVENTS.update(ev); _TYPES.update(ty)

FIXED = {"u8": "<B", "u16": "<H", "u32": "<I", "u64": "<Q", "i64": "<q", "bool": "<?"}


def _read(t, b, o):
    if isinstance(t, str):
        if t in FIXED:
            n = struct.calcsize(FIXED[t])
            if o + n > len(b): raise _Short
            return struct.unpack_from(FIXED[t], b, o)[0], o + n
        if t in ("i128", "u128"):
            if o + 16 > len(b): raise _Short
            return int.from_bytes(b[o:o + 16], "little", signed=t == "i128"), o + 16
        if t == "pubkey":
            if o + 32 > len(b): raise _Short
            return b58(b[o:o + 32]), o + 32
        if t == "string":
            n, o = _read("u32", b, o)
            if o + n > len(b): raise _Short
            return b[o:o + n].decode("utf-8", "replace"), o + n
        raise ValueError(f"type {t}")
    if "array" in t:
        sub, n = t["array"]; out = []
        for _ in range(n):
            v, o = _read(sub, b, o); out.append(v)
        return out, o
    if "vec" in t:
        n, o = _read("u32", b, o); out = []
        for _ in range(n):
            v, o = _read(t["vec"], b, o); out.append(v)
        return out, o
    if "option" in t:
        flag, o = _read("u8", b, o)
        return (_read(t["option"], b, o) if flag else (None, o))
    if "defined" in t:
        st = _TYPES[t["defined"]["name"]]
        return _fields(st["fields"], b, o, strict=True)
    raise ValueError(f"type {t}")


def _fields(fields, b, o, strict=False):
    out = {}
    for f in fields:
        try:
            v, o = _read(f["type"], b, o)
        except _Short:
            if strict: raise
            break                       # older event version: later fields absent
        out[f["name"]] = v
    return out, o


def raw(data):
    """-> (event name, field dict) or None."""
    ev = _EVENTS.get(bytes(data[:8]))
    if ev is None: return None
    name, fields = ev
    return name, _fields(fields, data, 8)[0]


def decode(data):
    r = raw(data)
    if r is None: return None
    name, f = r
    try:
        if name == "TradeEvent":
            row = dict(k="c", mint=f["mint"], user=f["user"], buy=f["is_buy"], sol=f["sol_amount"], tok=f["token_amount"],
                       vsol=f["virtual_sol_reserves"], vtok=f["virtual_token_reserves"], rsol=f["real_sol_reserves"],
                       fee=f.get("fee"), cfee=f.get("creator_fee"), creator=f.get("creator"), ts=f["timestamp"])
            if "quote_mint" in f: row["qmint"] = f["quote_mint"]
            return row
        if name in ("BuyEvent", "SellEvent"):
            buy = name == "BuyEvent"
            return dict(k="a", pool=f["pool"], user=f["user"], buy=buy,
                        quote=f["user_quote_amount_in"] if buy else f["user_quote_amount_out"],
                        base=f["base_amount_out"] if buy else f["base_amount_in"],
                        pq=f["pool_quote_token_reserves"], pb=f["pool_base_token_reserves"],
                        lpf=f["lp_fee"], pf=f["protocol_fee"], cf=f.get("coin_creator_fee"), ts=f["timestamp"])
        if name == "CreateEvent":
            return dict(k="new", mint=f["mint"], creator=f.get("creator"), user=f.get("user"), ts=f.get("timestamp"))
        if name == "CompletePumpAmmMigrationEvent":
            return dict(k="mig", mint=f["mint"], pool=f["pool"], qmint=f.get("quote_mint"), ts=f["timestamp"])
        if name == "CreatePoolEvent":
            return dict(k="pool", pool=f.get("pool"), bmint=f["base_mint"], qmint=f["quote_mint"],
                        creator=f["creator"], ts=f["timestamp"])
    except KeyError:
        return None                     # truncated before a required field
    return None


def identity(row, sig):
    """Event identity used to match live rows with canonical blocks (same fields in every tool)."""
    if row["k"] == "c": return ("c", sig, row["mint"], row["buy"], row["sol"], row["tok"], row["user"])
    if row["k"] == "a": return ("a", sig, row["pool"], row["buy"], row["quote"], row["base"], row["user"])
    return (row["k"], sig) + tuple(sorted((k, str(v)) for k, v in row.items() if k != "k"))
