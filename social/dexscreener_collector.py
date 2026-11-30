#!/usr/bin/env python3
"""Bounded prospective collector for DexScreener discovery feeds (trading-terminal discovery layer).

Runs on Don's Mac next to the recorder (Claude's workspace cannot reach api.dexscreener.com).
Standard library only (works on macOS /usr/bin/python3 3.9). No key, no login, public documented API.
DexScreener API terms allow non-commercial and commercial use; documented limit 60 requests/min for
these endpoints. This collector makes 6 requests per poll, one poll per 60 s by default (~6/min).

What it records (information-availability preserving):
  * observed_ms: the collector's own clock when the response arrived. Profiles carry no timestamp
    of their own, so first-seen time is the only honest availability time.
  * per poll, the ordered list of item ids for every endpoint (rank over time = what the feed showed),
  * each distinct item body once (sha256-deduplicated) with its first-seen time,
  * /metas/trending/v1 in full on every poll (DexScreener's own narrative categories with token counts,
    market cap, volume and change: a direct view of which narratives the terminal is surfacing).

Output: <out>/YYYY-MM-DD/{polls.jsonl, items.jsonl}  (UTC dates, append-only, one JSON object per line).

Usage:
  /usr/bin/python3 dexscreener_collector.py --out ~/pump/social_dx            # run until Ctrl-C
  /usr/bin/python3 dexscreener_collector.py --out ~/pump/social_dx --minutes 120
  /usr/bin/python3 dexscreener_collector.py --out /tmp/dx --once              # one poll, then exit
"""
import argparse, hashlib, json, os, random, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone

BASE = "https://api.dexscreener.com"
ENDPOINTS = {
    "profiles_latest": "/token-profiles/latest/v1",
    "takeovers_latest": "/community-takeovers/latest/v1",
    "boosts_latest": "/token-boosts/latest/v1",
    "boosts_top": "/token-boosts/top/v1",
    "ads_latest": "/ads/latest/v1",
    "metas_trending": "/metas/trending/v1",
}
UA = "memecoin-research-collector/1.0 (non-commercial research; contact via repo owner)"


def http_get(path, timeout=20):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def item_id(ep, it):
    if ep == "metas_trending":
        return it.get("slug") or it.get("name")
    return "%s:%s" % (it.get("chainId"), it.get("tokenAddress"))


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Collector:
    def __init__(self, out, fetch=http_get, clock=lambda: int(time.time() * 1000)):
        self.out, self.fetch, self.clock = out, fetch, clock
        self.seen = set()
        os.makedirs(out, exist_ok=True)

    def _paths(self, ms):
        d = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        p = os.path.join(self.out, d)
        os.makedirs(p, exist_ok=True)
        return os.path.join(p, "polls.jsonl"), os.path.join(p, "items.jsonl")

    def poll(self):
        rec = []
        for ep, path in ENDPOINTS.items():
            t0 = self.clock()
            try:
                status, data = self.fetch(path)
                err = None
            except urllib.error.HTTPError as e:
                status, data, err = e.code, None, "http %s" % e.code
            except Exception as e:  # network errors are recorded, never fatal
                status, data, err = None, None, type(e).__name__
            t1 = self.clock()
            items = data if isinstance(data, list) else (data.get("data", []) if isinstance(data, dict) else [])
            ids = [item_id(ep, it) for it in items if isinstance(it, dict)]
            pf, itf = self._paths(t1)
            with open(itf, "a") as f:
                for it in items:
                    if not isinstance(it, dict):
                        continue
                    h = sha([ep, it]) if ep != "metas_trending" else None
                    if ep == "metas_trending" or h not in self.seen:
                        if h:
                            self.seen.add(h)
                        f.write(json.dumps(dict(observed_ms=t1, endpoint=ep, id=item_id(ep, it), sha=h, item=it)) + "\n")
            rec.append(dict(endpoint=ep, request_ms=t0, observed_ms=t1, status=status, error=err, n=len(ids), ids=ids))
            if status == 429:
                time.sleep(30)
        with open(pf, "a") as f:
            for r in rec:
                f.write(json.dumps(r) + "\n")
        return rec


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a.add_argument("--interval", type=float, default=60.0)
    a.add_argument("--minutes", type=float, default=0, help="stop after N minutes (0 = run until Ctrl-C)")
    a.add_argument("--once", action="store_true")
    args = a.parse_args(argv)
    if args.interval < 10:
        sys.exit("interval below 10 s is not allowed (rate-limit courtesy)")
    c = Collector(os.path.expanduser(args.out))
    stop = time.time() + args.minutes * 60 if args.minutes else None
    while True:
        rec = c.poll()
        print(datetime.now(timezone.utc).isoformat(timespec="seconds"),
              " ".join("%s=%s/%s" % (r["endpoint"], r["status"], r["n"]) for r in rec), flush=True)
        if args.once or (stop and time.time() >= stop):
            break
        time.sleep(args.interval + random.uniform(0, 3))


if __name__ == "__main__":
    main()
