"""Discord adapter (consent-gated). Implemented and tested independently of deployment.

Deployment requires: (1) Don creates a bot application in the Discord developer portal; (2) the admins
of each server add the bot themselves; (3) the server is recorded in a consent registry (JSON) with the
admin's confirmation, the date, and the URL of the disclosure post that tells members their messages are
used for research. Messages from any guild or channel not in the registry are dropped before parsing.

Privacy and policy rules enforced here:
  * nothing is forwarded off-platform (no webhooks, no Telegram); storage is local, append-only;
  * author ids are salted-hashed, display names are never stored;
  * message text is stored for topic discovery; attachments are reduced to counts;
  * consent can be withdrawn: `withdrawn_at` in the registry stops ingestion from that moment.
Engagement (reactions, reply counts) is recorded as snapshots at observation time only.
"""
from __future__ import annotations
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional
from meme.evidence import Evidence, hash_author

ADAPTER = "discord_v1"


@dataclass
class Consent:
    guild_id: str
    channels: Optional[list]      # None = all channels the bot can read
    admin_confirmation: str       # free text reference (e.g. message link), required
    granted_at: int               # unix s
    disclosure_url: str           # required
    withdrawn_at: Optional[int] = None


def load_registry(path) -> dict:
    out = {}
    for g in json.load(open(path)):
        c = Consent(str(g["guild_id"]), g.get("channels"), g["admin_confirmation"], int(g["granted_at"]),
                    g["disclosure_url"], g.get("withdrawn_at"))
        if not c.admin_confirmation or not c.disclosure_url:
            raise ValueError(f"guild {c.guild_id}: consent record incomplete")
        out[c.guild_id] = c
    return out


def permitted(registry: dict, guild_id, channel_id, ts: int) -> bool:
    c = registry.get(str(guild_id)) if guild_id is not None else None
    if c is None or ts < c.granted_at or (c.withdrawn_at is not None and ts >= c.withdrawn_at):
        return False
    return c.channels is None or str(channel_id) in {str(x) for x in c.channels}


def to_evidence(msg: dict, registry: dict, salt: str, observed_ts: int) -> Optional[Evidence]:
    """msg: plain dict {id, guild_id, channel_id, author_id, content, created_ts, reactions, attachments, is_bot}."""
    if not permitted(registry, msg.get("guild_id"), msg.get("channel_id"), observed_ts):
        return None
    if msg.get("is_bot"):
        return None
    return Evidence(source="discord", adapter=ADAPTER, kind="post", text=msg.get("content") or "",
                    observed_ts=observed_ts, source_ts=msg.get("created_ts"),
                    source_item_id=f"{msg['guild_id']}:{msg['id']}", community=f"{msg['guild_id']}:{msg['channel_id']}",
                    author_key=hash_author(str(msg.get("author_id")), salt),
                    metrics={"reactions": int(msg.get("reactions") or 0), "attachments": int(msg.get("attachments") or 0)})


def run_bot(token: str, registry_path: str, store, salt: str):  # pragma: no cover - needs a live bot
    """Live runner. Requires `pip install discord.py` and the Message Content intent enabled by Don."""
    import discord
    reg = load_registry(registry_path)
    intents = discord.Intents.default(); intents.message_content = True
    client = discord.Client(intents=intents)

    @client.event
    async def on_message(m):
        now = int(datetime.now(timezone.utc).timestamp())
        e = to_evidence(dict(id=m.id, guild_id=getattr(m.guild, "id", None), channel_id=m.channel.id,
                             author_id=m.author.id, content=m.content, created_ts=int(m.created_at.timestamp()),
                             reactions=sum(r.count for r in m.reactions), attachments=len(m.attachments),
                             is_bot=m.author.bot), reg, salt, now)
        if e is not None:
            store.add(e); store.db.commit()
    client.run(token)
