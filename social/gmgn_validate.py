#!/usr/bin/env python3
"""One-off validation of the GMGN read-only API with Don's key (run on the Mac, ~2 minutes, ~40 calls).

Measures per route: HTTP status, response latency, rate-limit headers, top-level schema, list sizes,
per-field missingness, and *observation latency* = our observed time minus the item's own creation time
(call-outs: create_time; trenches/trending: created/open timestamps). Writes gmgn_validation.json.
The key is read from GMGN_API_KEY and is never printed or written.

  export GMGN_API_KEY=...        # paste in the terminal only
  cd ~/memecoin-research && /usr/bin/python3 -m social.gmgn_validate --out ~/pump/social_gmgn_validation
"""
import argparse, json, os, statistics, time, urllib.request, urllib.error


def http_with_headers(method, url, headers, body):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        hdr = {k: v for k, v in r.headers.items() if "limit" in k.lower() or "retry" in k.lower() or "reset" in k.lower()}
        return r.status, {"__headers": hdr, "body": json.loads(r.read().decode())}


def items_of(route, body):
    d = body.get("data", body) if isinstance(body, dict) else body
    if route == "/v1/callout/global":
        return (d or {}).get("list", []) if isinstance(d, dict) else []
    if route == "/v1/trenches" and isinstance(d, dict):
        return [x for k in ("new_creation", "pump", "near_completion", "completed") for x in (d.get(k) or [])]
    if route == "/v1/market/rank" and isinstance(d, dict):
        return d.get("rank", []) or []
    return d if isinstance(d, list) else ([d] if isinstance(d, dict) else [])


def created_s(route, x):
    for k in ("create_time", "created_timestamp", "creation_timestamp", "open_timestamp"):
        v = x.get(k)
        if v:
            v = float(v)
            return v / 1000 if v > 1e11 else v
    return None


def main(argv=None):
    from social.gmgn_readonly import GMGNReadOnly
    a = argparse.ArgumentParser(); a.add_argument("--out", required=True); a.add_argument("--repeats", type=int, default=3)
    args = a.parse_args(argv)
    out = os.path.expanduser(args.out)
    c = GMGNReadOnly(os.environ.get("GMGN_API_KEY", ""), out, transport=http_with_headers)
    report = {}

    def probe(name, fn):
        lat, stat, n, miss, obs_lag, hdrs, keys = [], [], [], {}, [], {}, set()
        for _ in range(args.repeats):
            r = fn(); stat.append(r["status"]); lat.append(r["observed_ms"] - r["request_ms"])
            if r["data"]:
                hdrs = r["data"].get("__headers", {}); body = r["data"].get("body")
                keys |= set(body.keys()) if isinstance(body, dict) else set()
                it = items_of(r["route"], body); n.append(len(it))
                for x in it:
                    for k, v in x.items():
                        miss.setdefault(k, [0, 0]); miss[k][1] += 1
                        if v in (None, "", [], {}):
                            miss[k][0] += 1
                    cs = created_s(r["route"], x)
                    if cs:
                        obs_lag.append(r["observed_ms"] / 1000 - cs)
            time.sleep(1.0)
        report[name] = dict(status=stat, latency_ms_median=statistics.median(lat), items=n, top_keys=sorted(keys),
                            rate_limit_headers=hdrs,
                            field_missing_share={k: round(m / t, 3) for k, (m, t) in sorted(miss.items())},
                            observation_lag_s=(dict(min=round(min(obs_lag), 1), median=round(statistics.median(obs_lag), 1),
                                                    max=round(max(obs_lag), 1)) if obs_lag else None))
        print(name, stat, f"{report[name]['latency_ms_median']} ms", n, flush=True)

    probe("callout_global", c.callouts)
    probe("trenches", c.trenches)
    probe("trending_1m", lambda: c.trending("1m"))
    probe("trending_5m", lambda: c.trending("5m"))
    json.dump(report, open(os.path.join(out, "gmgn_validation.json"), "w"), indent=1)
    print("written", os.path.join(out, "gmgn_validation.json"))


if __name__ == "__main__":
    main()
