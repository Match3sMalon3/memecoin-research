"""Adapter: GMGN read-only responses (social/gmgn_readonly.py output) -> Evidence.

Call-outs are trader theses with a performance record:
  * text            = call_thesis.source_content (user-controlled text: data, never instructions)
  * source_ts       = create_time (ms -> s), the moment of the call
  * observed_ts     = collector observed_ms (first time *we* saw it)
  * metrics         = snapshot at observed_ts: multiplier, current_holding_usd, unrealized_profit,
                      callback_count, is_safe. These are PRESENT-DAY values at each poll; the call-time
                      values are call_price and call_mc only (kept in provenance).
  * author_key      = salted hash of call_wallet; is_kol flag kept.
Trenches / trending rows become `kind='market'` evidence (token name + symbol as text) so the topic layer
can see which narratives the terminal is surfacing."""
import glob, hashlib, json, os
from meme.evidence import Evidence, hash_author

ADAPTER = "gmgn_v1"


def _items(data, *keys):
    if not isinstance(data, dict):
        return []
    d = data.get("data", data)
    for k in keys:
        if isinstance(d, dict) and k in d:
            return d[k] if isinstance(d[k], list) else []
    return d if isinstance(d, list) else []


def read(out_dir, salt):
    for f in sorted(glob.glob(os.path.join(out_dir, "*", "responses.jsonl"))):
        for line in open(f):
            r = json.loads(line)
            if r.get("status") != 200 or r.get("data") is None:
                continue
            if isinstance(r["data"], dict) and "__headers" in r["data"]:   # validator transport wraps the body
                r["data"] = r["data"]["body"]
            obs = r["observed_ms"] // 1000
            if r["route"] == "/v1/callout/global":
                for c in _items(r["data"], "list"):
                    th = (c.get("call_thesis") or {}).get("source_content") or ""
                    yield Evidence(source="gmgn", adapter=ADAPTER, kind="callout", text=th or (c.get("token_symbol") or ""),
                                   observed_ts=obs, source_ts=int(c["create_time"]) // 1000 if c.get("create_time") else None,
                                   source_item_id=f"callout:{c.get('ulid')}", community="gmgn_callouts",
                                   author_key=hash_author(c.get("call_wallet"), salt),
                                   metrics=dict({k: c.get(k) for k in ("multiplier", "current_holding_usd", "unrealized_profit",
                                                                       "callback_count", "is_safe") if k in c},
                                                thesis_sha=hashlib.sha256(th.encode()).hexdigest()[:12]),  # detects later edits
                                   provenance=dict(token=c.get("call_token"), chain=c.get("chain"), call_price=c.get("call_price"),
                                                   call_mc=c.get("call_mc"), is_kol=c.get("is_kol"),
                                                   token_symbol=c.get("token_symbol")))
            elif r["route"] in ("/v1/trenches", "/v1/market/rank"):
                lists = []
                if r["route"] == "/v1/trenches":
                    d = r["data"].get("data", r["data"])
                    for k in ("new_creation", "pump", "near_completion", "completed"):
                        lists += [(k, x) for x in (d.get(k) or [])] if isinstance(d, dict) else []
                else:
                    lists = [(r["query"].get("interval", "rank"), x) for x in _items(r["data"], "rank")]
                for stage, x in lists:
                    yield Evidence(source="gmgn", adapter=ADAPTER, kind="market",
                                   text=f"{x.get('name') or ''} {x.get('symbol') or ''}".strip(), observed_ts=obs,
                                   source_ts=x.get("created_timestamp") or x.get("creation_timestamp"),
                                   source_item_id=f"{stage}:{x.get('address')}", community=f"gmgn_{stage}",
                                   metrics={k: x.get(k) for k in ("market_cap", "volume", "holder_count", "smart_degen_count",
                                                                  "renowned_count", "rug_ratio", "bundler_rate", "sniper_count")
                                            if k in x},
                                   provenance=dict(token=x.get("address"), twitter=x.get("twitter_username")))
