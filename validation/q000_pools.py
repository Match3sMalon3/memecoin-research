#!/usr/bin/env python3
"""Resolve PumpSwap asset identities for a bounded recording, including pre-existing pools.

Separate engineering evidence only. A current account is not a historical price
or a tradable feature. No balances are requested. Emit aggregate counts to
stdout. The optional local evidence file records exactly when each pair was
observed. No RPC response changes the recording or a daily score.
"""
import argparse
import base64
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "recorder"))
import events as E
from public_rpc import Client, Unavailable
from q000_store import check_space, dumps, gzip, loads, read

# Frozen PumpSwap IDL: discriminator, bump, u16 index, creator, base, quote.
# https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_SWAP_README.md
IDL = read(ROOT / "recorder/idl/pump_amm.json")
TAG = bytes(next(a["discriminator"] for a in IDL["accounts"] if a["name"] == "Pool"))
PREFIX = 107
PROGRAM = E.b58dec(E.AMM)


def pair(key, value):
    """Verify owner, discriminator and the hash of the on-chain seeds with the stored bump."""
    if value is None:
        raise ValueError("missing_account")
    if value.get("owner") != E.AMM or value.get("executable") is not False:
        raise ValueError("wrong_owner_or_executable")
    data, encoding = value["data"]
    if encoding != "base64":
        raise ValueError("wrong_encoding")
    raw = base64.b64decode(data, validate=True)
    if len(raw) != PREFIX or raw[:8] != TAG:
        raise ValueError("bad_pool_prefix")
    seeds = b"pool" + raw[9:107] + raw[8:9]
    address = hashlib.sha256(seeds + PROGRAM + b"ProgramDerivedAddress").digest()
    if E.b58(address) != key:
        raise ValueError("seed_mismatch")
    base, quote = raw[43:75], raw[75:107]
    if base == quote or not any(base) or not any(quote):
        raise ValueError("invalid_pair")
    return E.b58(base), E.b58(quote)


def collect(paths):
    """Scope all counts to traded pools, not every creation."""
    trades, created, conflicts = Counter(), {}, set()
    latest = 0
    for path in sorted(paths):
        with gzip.open(path, "rb") as src:
            for line in src:
                r = loads(line)
                if r.get("live"):
                    continue  # original v3 redundant backfill
                if r["k"] == "a":
                    trades[r["pool"]] += 1
                    latest = max(latest, r["s"])
                if r["k"] == "pool" and r.get("pool"):
                    pool, observed = r["pool"], (r["bmint"], r["qmint"])
                    if created.setdefault(pool, observed) != observed:
                        conflicts.add(pool)
    return trades, created, conflicts, latest


def resolve(paths, client, evidence=None):
    trades, created, conflicts, latest = collect(paths)
    keys = sorted(trades)
    report = Counter(pools=len(keys), trades=sum(trades.values()), verified_pools=0,
                     verified_trades=0, cross_checked_pools=0, cross_checked_trades=0,
                     creation_conflicts=0, pair_disagreements=0)
    unresolved = Counter()
    distinct_quotes = set()
    low = high = None
    for i in range(0, len(keys), 100):
        batch = keys[i:i+100]
        try:
            reply = client.call("getMultipleAccounts", [batch, dict(
                encoding="base64", commitment="finalized", minContextSlot=latest,
                dataSlice=dict(offset=0, length=PREFIX))])
            slot = reply["context"]["slot"]
            values = reply["value"]
            if type(slot) is not int or slot < latest or not isinstance(values, list) or len(values) != len(batch):
                raise ValueError("invalid batch")
            low = min(low, slot) if low is not None else slot
            high = max(high, slot) if high is not None else slot
        except (Unavailable, ValueError, KeyError, TypeError):
            unresolved["unavailable_or_bad_batch"] += len(batch)
            continue
        for key, value in zip(batch, values):
            n = trades[key]
            if key in conflicts:
                report["creation_conflicts"] += 1
                unresolved["creation_conflict"] += 1
                continue
            try:
                observed = pair(key, value)
            except (KeyError, ValueError, TypeError, AttributeError) as err:
                reason = str(err)
                if reason not in {"missing_account", "wrong_owner_or_executable", "wrong_encoding",
                                  "bad_pool_prefix", "seed_mismatch", "invalid_pair"}:
                    reason = "malformed_account"
                unresolved[reason] += 1
                continue
            if key in created:
                if created[key] != observed:
                    report["pair_disagreements"] += 1
                    unresolved["pair_disagreement"] += 1
                    continue
                report["cross_checked_pools"] += 1
                report["cross_checked_trades"] += n
            report["verified_pools"] += 1
            report["verified_trades"] += n
            distinct_quotes.add(observed[1])
            if evidence is not None:
                evidence.write(dumps(dict(pool=key, bmint=observed[0], qmint=observed[1],
                                 source=client.peer, context_slot=slot, observed_at=int(time.time()),
                                 matched_creation=key in created)) + b"\n")
    report["pools_with_creation"] = len(trades.keys() & created.keys())
    report["trades_with_creation"] = sum(n for k,n in trades.items() if k in created)
    report["unresolved_trades"] = sum(trades.values()) - report["verified_trades"]
    return dict(counts=dict(report), unresolved_pools=dict(unresolved), source=client.peer,
                distinct_verified_quote_mints=len(distinct_quotes), context_slot_range=[low, high],
                latest_trade_slot=latest, rpc_requests=client.calls)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--evidence", type=Path, help="optional new file for local identity evidence")
    args = ap.parse_args()
    if len(set(p.resolve() for p in args.files)) != len(args.files):
        ap.error("repeated input path")
    client = Client("https://api.mainnet-beta.solana.com", interval=1.25)
    if args.evidence:
        check_space(args.evidence.parent)
        os.umask(0o077)
        with args.evidence.open("xb") as out:
            result = resolve(args.files, client, out)
    else:
        result = resolve(args.files, client)
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["unresolved_pools"] or not result["counts"]["pools"]:
        sys.exit(1)
