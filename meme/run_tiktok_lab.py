"""First viable source adapter run: TikTok Creative Center daily trending hashtags (historical virality lab).
Non-commercial licence (CC-BY-NC-4.0): research use only. No token data overlaps (2024-05 to 2025-07),
so this run tests discovery and virality measurement, not narrative-to-token prediction.
Fixed settings declared before the run: MiniLM, topic threshold 0.60, window 1 day, default alert rule."""
import json, hashlib, time
import numpy as np, pandas as pd
from huggingface_hub import HfApi
from meme.adapters.tiktok_trending import load, to_evidence, REPO
from meme.topics import minilm_embedder
from meme.engine import Engine
from meme.virality import emerging_alerts, DEFAULT_RULE

t0 = time.time()
df, path = load()
sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
rev = HfApi().dataset_info(REPO).sha
prov = dict(repo=REPO, revision=rev, file_sha256=sha, licence="cc-by-nc-4.0")
eng = Engine(minilm_embedder(), threshold=0.60)
n_new = eng.ingest(to_evidence(df, prov))
t_end = int(pd.Timestamp(df.date.max(), tz="UTC").timestamp()) + 2 * 86400
ev = eng.build(t_end, growth_metric="publish_count")
grid = np.arange(ev.ts.min(), ev.ts.max() + 7 * 86400, 86400)
s = eng.series(ev, 86400, grid, growth_metric="publish_count")
# single-community source (US only): diffusion is unobservable, so the community condition is dropped
RULE = dict(DEFAULT_RULE, min_communities=1)
a = emerging_alerts(s, rule=RULE)
a["birth_text"] = a.topic.map(lambda k: eng.topics.birth_text[k])
a["size_items"] = a.topic.map(lambda k: eng.topics.n[k])
s.to_parquet("meme/out_tiktok_series.parquet", index=False)
a.to_parquet("meme/out_tiktok_alerts.parquet", index=False)
al = a[a.alerted]
summary = dict(
    provenance=prov, rows=len(df), countries=sorted(df.country_code.unique().tolist()),
    date_range=[df.date.min(), df.date.max()], items_country_hashtag=n_new, events=len(ev),
    topics=len(eng.topics.n), topics_multi_item=int((np.array(eng.topics.n) > 1).sum()),
    rule=RULE, diffusion_observable=False, min_velocity_q75_nonzero=float(s.velocity[s.velocity > 0].quantile(0.75)),
    alerts=int(len(al)), confirmed=int(al.confirmed.sum()), false_alerts=int((~al.confirmed.astype(bool)).sum()),
    alert_precision=round(float(al.confirmed.mean()), 4) if len(al) else None,
    never_alerted_topics=int((~a.alerted).sum()),
    never_alerted_but_persistent_ge7=int(((~a.alerted) & (a.active_windows >= 7)).sum()),
    examples_confirmed=al[al.confirmed.astype(bool)].sort_values("peak_velocity", ascending=False).head(12)[["birth_text", "size_items", "peak_velocity", "active_windows"]].to_dict("records"),
    examples_false=al[~al.confirmed.astype(bool)].sort_values("peak_velocity", ascending=False).head(12)[["birth_text", "size_items", "peak_velocity", "active_windows"]].to_dict("records"),
    runtime_s=round(time.time() - t0, 1), label="historical virality laboratory; not memecoin evidence")
json.dump(summary, open("meme/out_tiktok_summary.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in summary.items() if not k.startswith("examples")}, indent=1, default=str))
print("confirmed:", [e["birth_text"] for e in summary["examples_confirmed"]])
print("false:", [e["birth_text"] for e in summary["examples_false"]])
