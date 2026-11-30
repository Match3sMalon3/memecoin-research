"""Adapter: human-in-the-loop log (authorised route for X, Discord and TikTok while automated access is
unavailable). Don records posts he personally sees, in a CSV with columns:
  platform, url, author, community, text, source_ts (ISO, as shown on the post), observed_ts (ISO, when he saw it)
Authors are salted-hashed on ingestion; the raw CSV stays on Don's machine and is not committed."""
import csv
from datetime import datetime
from meme.evidence import Evidence, hash_author

ADAPTER = "manual_log_v1"


def _ts(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()) if s else None


def read(path, salt):
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            obs = _ts(r["observed_ts"])
            if obs is None:
                raise ValueError("observed_ts is required for every manual entry")
            yield Evidence(source=r["platform"].strip().lower(), adapter=ADAPTER, kind="manual", text=r["text"],
                           observed_ts=obs, source_ts=_ts(r.get("source_ts")), source_item_id=r.get("url") or None,
                           community=r.get("community") or None, author_key=hash_author(r.get("author"), salt),
                           url=r.get("url") or None)
