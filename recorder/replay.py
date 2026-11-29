"""
replay.py (29 Nov 2026) — load recorder data in one of two replay modes. Addresses referee finding D12.

  canonical    what the market actually did: live rows + back-filled rows, one row per event identity,
               in canonical order (slot, transaction position, event ordinal) where known. Use it for prices,
               fills and outcomes.
  information  what we could have known: live rows only, each visible from its receipt time recv_ms.
               Use it for every signal and decision. A back-filled event is never visible to a decision.

Every row keeps its provenance: source ('live' | 'backfill' | 'both'), recv_ms (None if never received live),
and for back-filled rows block_time, tx_pos, ix_group, ix_pos, event_ordinal.
A strategy must take signals from 'information' and fills from 'canonical'; mixing them the other way is
look-ahead by construction.
"""
import glob, gzip, json, os

FIELDS = ["recv_ms", "slot", "sig", "mint", "is_buy", "sol", "tokens", "user", "block_ts", "v_sol", "v_tokens",
          "real_sol", "protocol_fee_sol", "creator_fee_sol", "creator"]


def _rows(pattern):
    for f in sorted(glob.glob(pattern)):
        try:
            with gzip.open(f, "rt") as fh:
                for line in fh:
                    try: yield json.loads(line)
                    except ValueError: continue
        except (EOFError, OSError):
            continue


def key(r):
    return (r[2], r[3], bool(r[4]), round(r[5] * 1e9), round(r[6] * 1e6), r[7])


def load(folder, mode):
    assert mode in ("canonical", "information")
    live = {}
    for r in _rows(os.path.join(folder, "pump_*.jsonl.gz")):
        k = key(r); d = dict(zip(FIELDS, r[:15]), source="live")
        live.setdefault(k, []).append(d)
    if mode == "information":
        out = [d for v in live.values() for d in v]
        out.sort(key=lambda d: (d["recv_ms"], d["slot"]))
        return out
    out = []; used = {}
    for r in _rows(os.path.join(folder, "backfill", "pump_backfill_*.jsonl.gz")):
        k = key(r); d = dict(zip(FIELDS, r[:15]))
        d.update(block_time=r[16], tx_pos=r[17], ix_group=r[18], ix_pos=r[19], event_ordinal=r[20])
        n = used.get(k, 0); lv = live.get(k, [])
        if n < len(lv):                      # same event seen live: keep its receipt time
            d["recv_ms"] = lv[n]["recv_ms"]; d["source"] = "both"; used[k] = n + 1
        else:
            d["recv_ms"] = None; d["source"] = "backfill"
        out.append(d)
    for k, lv in live.items():               # live events in slots that were never back-filled
        for d in lv[used.get(k, 0):]:
            out.append(dict(d, tx_pos=None, event_ordinal=None))
    out.sort(key=lambda d: (d["slot"], d["tx_pos"] if d.get("tx_pos") is not None else 10**9,
                            d.get("event_ordinal") or 0, d["recv_ms"] or 0))
    return out
