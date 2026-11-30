"""Integrated research terminal: one pipeline over every component.

  python3 -m terminal demo [--minilm]                       end-to-end synthetic demonstration (deterministic)
  python3 -m terminal status --ws WS                        what the workspace holds
  python3 -m terminal ingest --ws WS --source gmgn|dexscreener|discord|manual|tiktok --path P [--salt S]
  python3 -m terminal discover --ws WS --until ISO [--window-h 1]   topics, virality, alerts (as of a time)
  python3 -m terminal theses --ws WS --until ISO            thesis components + caller bias report
  python3 -m terminal families --source loopholetape|oct15 [--tracker v02]
  python3 -m terminal select --source loopholetape          launch-selection lab + decay monitor
  python3 -m terminal simulate --preset NAME                competition simulator presets
  python3 -m terminal ledger --ws WS                        prospective paper decisions and outcomes

Information discipline everywhere: the clock only moves forward; evidence is read by observed time;
engagement values come from snapshots observed at or before the clock; outcomes only after the horizon.
"""
from __future__ import annotations
import argparse, json, sys
from datetime import datetime, timezone
import numpy as np, pandas as pd

from meme.engine import Engine
from meme.topics import hashed_ngram_embedder, minilm_embedder
from meme.virality import emerging_alerts
from meme.theses import ThesisScorer, call_snapshots, performance_at, bias_report
from meme.evidence import Evidence, hash_author
from narrative.stream import FamilyTracker
from lab.decay import page_hinkley_calibrated
from lab.sim import Params, experiment
from terminal.workspace import Workspace
from terminal import execution as X
from terminal.synthetic import world, price_at


def _iso(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


# --------------------------------------------------------------------------- demo
def demo(minilm=False, seed=7, verbose=True):
    W = world(seed)
    ws = Workspace()
    emb = minilm_embedder() if minilm else hashed_ngram_embedder()
    eng = Engine(emb, threshold=0.6 if minilm else 0.5, store=ws.store)
    eng.ingest(W["posts"])
    # call-outs: one evidence item per call, multiplier snapshots every 10 min observed from the curve
    for c in W["calls"]:
        path = W["curves"][c["mint"]]; s0 = price_at(path, c["t"])
        for k in range(0, 18):
            o = c["t"] + 30 + 600 * k
            s = price_at(path, o)
            if s is None:
                continue
            ws.store.add(Evidence(source="gmgn", adapter="synthetic", kind="callout", text=c["thesis"], observed_ts=o,
                                  source_ts=c["t"], source_item_id=f"callout:{c['ulid']}", author_key=hash_author(c["author"], "s"),
                                  community="gmgn_callouts", provenance=dict(token=c["mint"]),
                                  metrics=dict(multiplier=round(s[1] / s0[1], 4), current_holding_usd=100 if k < 3 else 0)))
    ws.store.db.commit()
    T_end = W["start"] + W["T"]
    ev = eng.build(T_end)
    grid = np.arange(W["start"] + 600, T_end + 1, 600)          # fixed: grid began 1 h late, so early decisions saw no attention
    series = eng.series(ev, 3600, grid)
    ft = FamilyTracker(contain=False)
    fam_rows = {l.mint: ft.add(l) for l in W["launches"]}
    scorer = ThesisScorer()
    LAT, H, SIZE = 8, 3600, 0.5
    decided = []
    for l in W["launches"]:
        t_dec = l.ts + 600                                            # decide 10 min after launch (a call posted at +5 min is first observed at +5.5 min)
        if t_dec + H > T_end:
            continue
        a = eng.associate([dict(mint=l.mint, ts=t_dec, name=l.name, symbol=l.symbol)], ev, lookback=3 * 3600, theta=0.3)[0]
        st = series[(series.topic == a["topic"]) & (series.t <= t_dec)].tail(1) if a["topic"] is not None else series.iloc[0:0]
        calls = [c for c in call_snapshots(ws.store, t_dec).values() if c["item"]["provenance"] and json.loads(c["item"]["provenance"]).get("token") == l.mint]
        comps = scorer.score([calls[0]["item"]["text"]])[0] if calls else {}
        s = price_at(W["curves"][l.mint], t_dec + LAT)
        info = dict(t=t_dec, family_rank=fam_rows[l.mint]["rank_in_family"], family_prior_1h=fam_rows[l.mint]["family_n_prior_3600s"],
                    narrative_verified=a["verified"], narrative_lead_s=a["lead_s"],
                    topic_velocity=float(st.velocity.iloc[0]) if len(st) else 0.0,
                    topic_accel=float(st.acceleration.iloc[0]) if len(st) else 0.0,
                    topic_breadth=int(st.breadth.iloc[0]) if len(st) else 0,
                    thesis_components=sorted(k for k, v in comps.items() if v["present"]), real_sol=s[3] if s else None)
        # demo policy (fixed, illustrative only): narrative verified, attention still rising, early in family, curve not crowded
        go = bool(info["narrative_verified"] and info["topic_accel"] > 0 and info["topic_breadth"] >= 5
                  and (info["family_rank"] or 99) <= 2 and (info["real_sol"] or 0) < 40)
        ws.decide(t_dec, l.mint, "demo_v1", "buy" if go else "skip", SIZE if go else 0.0, info, H)
        decided.append(l.mint)

    def outcome(mint, d, h, now):
        s_in, s_out = price_at(W["curves"][mint], d + LAT), price_at(W["curves"][mint], d + h + LAT)
        if s_in is None or s_out is None or s_out[0] > now:
            return None
        tok, after, cost = X.buy(s_in[1], s_in[2], s_in[3], SIZE)
        # the exit state is the observed curve at the horizon; our own buy's impact is carried over
        add = after[0] - s_in[1]                                          # our net SOL in the curve
        vs = s_out[1] + add; vt = s_out[1] * s_out[2] / vs; rs = s_out[3] + add   # assumption A9: our buy shifts the observed exit state
        proceeds = X.sell(vs, vt, rs, tok)
        return dict(net_sol=None if proceeds is None else round(proceeds - cost, 4), sell_failed=proceeds is None,
                    real_sol_in=round(s_in[3], 2), real_sol_out=round(s_out[3], 2))
    ws.resolve(T_end + LAT, outcome)
    D = pd.DataFrame(ws.decisions())
    D["net"] = D.outcome_json.map(lambda j: json.loads(j)["net_sol"] if j else None)
    buys = D[D.action == "buy"]; skips = D[D.action == "skip"]
    alerts = emerging_alerts(series, min_velocity=float(series.velocity[series.velocity > 0].quantile(0.5)))
    sim = experiment(Params(T=120, alpha=0.02, gamma=1.0), range(20))
    # counterfactual: what every skipped launch would have returned (resolved the same way)
    cf = [outcome(m, int(d), 3600, T_end + LAT) for m, d in zip(skips.mint, skips.decided_at)]
    cf_net = [c["net_sol"] for c in cf if c and c["net_sol"] is not None]
    pnl = buys.net.dropna().values
    rep = dict(label="SYNTHETIC end-to-end demonstration; not evidence",
               evidence_items=len(ws.store.visible(T_end)), topics=len(eng.topics.n), alerts=int(alerts.alerted.sum()),
               confirmed_alerts=int(alerts.confirmed.fillna(False).sum()), launches=len(W["launches"]),
               families=len({r["family_id"] for r in fam_rows.values()}), decisions=len(D), buys=len(buys),
               resolved=int(D.resolved_at.notna().sum()), buy_net_mean=round(float(np.mean(pnl)), 4) if len(pnl) else None,
               skip_counterfactual_net_mean=round(float(np.mean(cf_net)), 4) if cf_net else None,
               decay_alarms=page_hinkley_calibrated(pnl, warmup=3) if len(pnl) > 4 else [],
               simulator_reference=dict(first_win=sim["first_win"], null=sim["null"]),
               caller_bias=bias_report(call_snapshots(ws.store, T_end), horizons=(3600,)))
    if verbose:
        print(json.dumps(rep, indent=1, default=str))
    return rep, ws, D


# --------------------------------------------------------------------------- data-source commands
def ingest(ws, source, path, salt):
    if source == "gmgn":
        from meme.adapters.gmgn import read; it = read(path, salt)
    elif source == "dexscreener":
        from meme.adapters.dexscreener import read; it = read(path)
    elif source == "manual":
        from meme.adapters.manual_log import read; it = read(path, salt)
    elif source == "tiktok":
        from meme.adapters.tiktok_trending import load, to_evidence; df, p = load(path); it = to_evidence(df, dict(file=p))
    elif source == "discord":
        raise SystemExit("discord evidence is written live by meme.adapters.discord_bot.run_bot into the workspace")
    else:
        raise SystemExit(f"unknown source {source}")
    return ws.store.add_many(it)


def status(ws):
    c = ws.db.execute("select source, kind, count(*), min(first_observed_ts), max(first_observed_ts) from items group by 1,2").fetchall()
    d = ws.db.execute("select policy, action, count(*), sum(resolved_at is not null) from decisions group by 1,2").fetchall()
    return dict(evidence=[dict(source=a, kind=b, n=n, first=f, last=l) for a, b, n, f, l in c],
                decisions=[dict(policy=a, action=b, n=n, resolved=r) for a, b, n, r in d])


def discover(ws, until, window_h=1, minilm=False):
    eng = Engine(minilm_embedder() if minilm else hashed_ngram_embedder(), store=ws.store)
    ev = eng.build(until)
    if ev.empty:
        return dict(topics=0)
    W = int(window_h * 3600)
    grid = np.arange(ev.ts.min() + W, until + 1, W)
    s = eng.series(ev, W, grid); a = emerging_alerts(s)
    a["label"] = a.topic.map(lambda k: eng.topics.birth_text[k])
    return dict(topics=len(eng.topics.n), alerts=a[a.alerted].sort_values("alert_t").tail(20).to_dict("records"))


def theses(ws, until, minilm=False):
    calls = call_snapshots(ws.store, until)
    sc = ThesisScorer(embed=minilm_embedder() if minilm else None).score([c["item"]["text"] for c in calls.values()])
    comp = pd.DataFrame([{k: v["present"] for k, v in r.items()} for r in sc]).mean().round(3).to_dict() if sc else {}
    return dict(calls=len(calls), component_share=comp, callers=bias_report(calls))


def main(argv=None):
    a = argparse.ArgumentParser(prog="terminal"); sub = a.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("demo"); p.add_argument("--minilm", action="store_true")
    for name in ("status", "ledger"):
        p = sub.add_parser(name); p.add_argument("--ws", required=True)
    p = sub.add_parser("ingest"); p.add_argument("--ws", required=True); p.add_argument("--source", required=True)
    p.add_argument("--path", required=True); p.add_argument("--salt", default="change-me-locally")
    p = sub.add_parser("discover"); p.add_argument("--ws", required=True); p.add_argument("--until", required=True)
    p.add_argument("--window-h", type=float, default=1); p.add_argument("--minilm", action="store_true")
    p = sub.add_parser("theses"); p.add_argument("--ws", required=True); p.add_argument("--until", required=True)
    p = sub.add_parser("families"); p.add_argument("--source", default="loopholetape"); p.add_argument("--tracker", default="v02")
    p = sub.add_parser("select"); p.add_argument("--source", default="loopholetape")
    p = sub.add_parser("simulate"); p.add_argument("--preset", default="baseline_decaying_attention")
    r = a.parse_args(argv)
    if r.cmd == "demo":
        demo(r.minilm); return
    if r.cmd == "families":
        import runpy; sys.argv = ["run_lt", r.tracker]; runpy.run_module("narrative.run_lt", run_name="__main__"); return
    if r.cmd == "select":
        import runpy; runpy.run_module("lab.run_selection_lt", run_name="__main__"); return
    if r.cmd == "simulate":
        import lab.sweep_sim as sw  # noqa: F401  (runs the declared sweep; presets live there)
        return
    ws = Workspace(r.ws)
    if r.cmd == "status":
        out = status(ws)
    elif r.cmd == "ledger":
        out = ws.decisions()
    elif r.cmd == "ingest":
        out = dict(new_items=ingest(ws, r.source, r.path, r.salt))
    elif r.cmd == "discover":
        out = discover(ws, _iso(r.until), r.window_h, r.minilm)
    elif r.cmd == "theses":
        out = theses(ws, _iso(r.until))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
