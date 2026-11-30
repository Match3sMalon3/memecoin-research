"""Adapter: DexScreener discovery feeds, from social/dexscreener_collector.py output (items.jsonl).
observed_ms is the collector's clock (availability='observed'). Profiles have no source timestamp;
community takeovers carry claimDate (used as source_ts only)."""
import json, glob, os
from datetime import datetime
from meme.evidence import Evidence

ADAPTER = "dexscreener_v1"


def _ts(s):
    try:
        return int(datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp())
    except Exception:
        return None


def read(out_dir):
    for f in sorted(glob.glob(os.path.join(out_dir, "*", "items.jsonl"))):
        for line in open(f):
            r = json.loads(line); it = r["item"]; ep = r["endpoint"]
            if ep == "metas_trending":
                text = f"{it.get('name', '')} {it.get('description', '') or ''}".strip()
                yield Evidence(source="dexscreener", adapter=ADAPTER, kind="meta", text=text,
                               observed_ts=r["observed_ms"] // 1000, source_item_id=f"meta:{it.get('slug')}",
                               community="dexscreener_metas",
                               metrics={k: it.get(k) for k in ("tokenCount", "marketCap", "volume", "liquidity") if k in it})
            else:
                if it.get("chainId") != "solana":
                    continue
                yield Evidence(source="dexscreener", adapter=ADAPTER, kind="profile",
                               text=(it.get("description") or "").strip(), observed_ts=r["observed_ms"] // 1000,
                               source_ts=_ts(it.get("claimDate")), source_item_id=f"{ep}:{it.get('tokenAddress')}",
                               community=ep, url=it.get("url"),
                               provenance=dict(token=it.get("tokenAddress"),
                                               links=[l.get("url") for l in it.get("links", []) or []]))
