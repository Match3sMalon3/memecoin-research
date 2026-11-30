#!/usr/bin/env python3
"""GMGN read-only research adapter (runs on Don's Mac; Claude's workspace cannot reach openapi.gmgn.ai).

Built from a static audit of GMGNAI/gmgn-skills (commit 3a8cd51, MIT). Read routes use "exist" auth:
an X-APIKEY header plus `timestamp` and `client_id` query parameters. No signature, no private key.

Safety properties (enforced in code and tested):
  * Only routes in READ_ROUTES can be called. Trade, order, cooking (token creation) and follow-wallet
    routes are refused before any network call.
  * GMGN_PRIVATE_KEY is never read; if it is present in the environment the adapter refuses to start,
    so a trading-capable configuration cannot be used by accident.
  * Client-side leaky bucket at the Free plan rate (5 weight-units/s, capacity 5) using GMGN's published
    per-route weights.
  * Every response is written append-only with the collector's own observed_ms; nothing is overwritten.
    Values such as `multiplier` or `current_holding_usd` are *present-day* snapshots: they are stored as
    snapshots at observed_ms and must never be read as historical values.

API key: Don creates it at gmgn.ai/ai by uploading an Ed25519 *public* key (a request-signing key, not a
wallet key). The key is read from the GMGN_API_KEY environment variable only and is never written to disk
by this adapter or printed.

Usage (Mac):
  export GMGN_API_KEY=...            # in the shell only; never commit
  /usr/bin/python3 gmgn_readonly.py --out ~/pump/social_gmgn --minutes 60
"""
import argparse, json, os, random, sys, time, uuid, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone

HOST = "https://openapi.gmgn.ai"
# route -> (method, weight) ; weights from the skill docs' rate-limit tables
READ_ROUTES = {
    "/v1/trenches": ("POST", 2),
    "/v1/market/rank": ("GET", 3),
    "/v1/callout/global": ("POST", 3),
    "/v1/market/token_signal": ("POST", 1),
    "/v1/market/hot_searches": ("POST", 3),
    "/v1/token/info": ("GET", 1),
    "/v1/token/security": ("GET", 1),
    "/v1/token/pool_info": ("GET", 1),
    "/v1/market/token_top_holders": ("GET", 5),
    "/v1/market/token_top_traders": ("GET", 5),
    "/v1/market/token_kline": ("GET", 2),
    "/v1/user/kol": ("GET", 1),
    "/v1/user/smartmoney": ("GET", 1),
}
FORBIDDEN_PREFIXES = ("/v1/trade/", "/v1/cooking/")
UA = "memecoin-research-readonly/1.0"


class Refused(Exception):
    pass


class Bucket:
    """Leaky bucket: `rate` weight units per second, `capacity` burst."""
    def __init__(self, rate=5.0, capacity=5.0, clock=time.monotonic, sleep=time.sleep):
        self.rate, self.cap, self.level = rate, capacity, 0.0
        self.clock, self.sleep, self.t = clock, sleep, clock()

    def take(self, w):
        if w > self.cap:
            raise Refused(f"route weight {w} exceeds plan capacity {self.cap}")
        while True:
            now = self.clock()
            self.level = max(0.0, self.level - (now - self.t) * self.rate); self.t = now
            if self.level + w <= self.cap + 1e-9:   # float tolerance (an exact-boundary loop hung in testing)
                self.level += w
                return
            self.sleep((self.level + w - self.cap) / self.rate)


def http(method, url, headers, body):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, json.loads(r.read().decode())


class GMGNReadOnly:
    def __init__(self, api_key, out, transport=http, bucket=None, clock_ms=lambda: int(time.time() * 1000)):
        if os.environ.get("GMGN_PRIVATE_KEY"):
            raise Refused("GMGN_PRIVATE_KEY is set: refusing to run (this adapter is read-only by design)")
        if not api_key:
            raise Refused("GMGN_API_KEY missing")
        self._key, self.out, self.transport = api_key, out, transport
        self.bucket = bucket or Bucket()
        self.clock_ms = clock_ms
        os.makedirs(out, exist_ok=True)

    def call(self, route, query=None, body=None):
        if route.startswith(FORBIDDEN_PREFIXES) or route not in READ_ROUTES:
            raise Refused(f"route not allowed in read-only adapter: {route}")
        method, w = READ_ROUTES[route]
        self.bucket.take(w)
        q = dict(query or {}); q.update(timestamp=int(time.time()), client_id=str(uuid.uuid4()))
        url = f"{HOST}{route}?{urllib.parse.urlencode(q, doseq=True)}"
        headers = {"X-APIKEY": self._key, "User-Agent": UA, "Content-Type": "application/json"}
        t0 = self.clock_ms()
        try:
            status, data = self.transport(method, url, headers, body if method == "POST" else None)
            err = None
        except urllib.error.HTTPError as e:
            status, data, err = e.code, None, f"http {e.code}"
        except Exception as e:
            status, data, err = None, None, type(e).__name__
        t1 = self.clock_ms()
        rec = dict(route=route, query={k: v for k, v in (query or {}).items()}, body=body, request_ms=t0,
                   observed_ms=t1, status=status, error=err, data=data)
        day = datetime.fromtimestamp(t1 / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        os.makedirs(os.path.join(self.out, day), exist_ok=True)
        with open(os.path.join(self.out, day, "responses.jsonl"), "a") as f:
            f.write(json.dumps(rec) + "\n")
        return rec

    # convenience pollers (Solana)
    def trenches(self, limit=50):
        sec = {"filters": ["offchain", "onchain"], "launchpad_platform_v2": True, "limit": limit}
        body = {"version": "v2", **{t: dict(sec) for t in ("new_creation", "near_completion", "completed")}}
        return self.call("/v1/trenches", {"chain": "sol"}, body)   # body shape as buildTrenchesBody (audited)

    def trending(self, interval="1m", limit=50):
        return self.call("/v1/market/rank", {"chain": "sol", "interval": interval, "limit": limit})

    def callouts(self, limit=50):
        return self.call("/v1/callout/global", {}, {"chains": ["sol"], "limit": limit})


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a.add_argument("--interval", type=float, default=60.0)
    a.add_argument("--minutes", type=float, default=0)
    a.add_argument("--once", action="store_true")
    args = a.parse_args(argv)
    c = GMGNReadOnly(os.environ.get("GMGN_API_KEY", ""), os.path.expanduser(args.out))
    stop = time.time() + args.minutes * 60 if args.minutes else None
    while True:
        rs = [c.trenches(), c.trending("1m"), c.trending("5m"), c.callouts()]
        print(datetime.now(timezone.utc).isoformat(timespec="seconds"),
              " ".join(f"{r['route']}={r['status']}" for r in rs), flush=True)
        if args.once or (stop and time.time() >= stop):
            break
        time.sleep(args.interval + random.uniform(0, 3))


if __name__ == "__main__":
    main()
