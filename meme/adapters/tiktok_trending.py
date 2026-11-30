"""Adapter: TikTok Creative Center daily trending hashtags (HF dataset lingbow/tiktok-trending-hashtags-music,
CC-BY-NC-4.0: non-commercial research use only). Historical virality laboratory, May 2024 - Jul 2025.

Each row is one hashtag's rank on one date in one country (aggregate ranking, not posts: no authors).
* source_ts   = ranking date 00:00 UTC
* observed_ts = ranking date + 1 day, marked availability='assumed' (the dataset does not record when
                each daily ranking was scraped; we assume it was visible by the next day, never earlier)
* item        = one (country, hashtag) pair; each date adds a metric *snapshot* (rank, publish_count,
                video_views as recorded that day). Counts are never carried backward.
"""
import pandas as pd
from meme.evidence import Evidence

REPO = "lingbow/tiktok-trending-hashtags-music"
ADAPTER = "tiktok_trending_v1"


def load(path=None, revision="refs/convert/parquet"):
    if path is None:
        from huggingface_hub import hf_hub_download
        path = hf_hub_download(REPO, "trending_hashtags/train/0000.parquet", repo_type="dataset", revision=revision)
    return pd.read_parquet(path), path


def to_evidence(df: pd.DataFrame, provenance: dict, window_days=7):
    # each date carries three rankings (7, 30, 120-day windows); keep one so snapshots are not tripled
    df = df[df.window_days == window_days]
    df = df.sort_values(["date", "country_code", "rank"])
    for r in df.itertuples(index=False):
        d0 = int(pd.Timestamp(r.date, tz="UTC").timestamp())
        yield Evidence(source="tiktok", adapter=ADAPTER, kind="ranking", text=str(r.hashtag_name),
                       source_ts=d0, observed_ts=d0 + 86400,
                       source_item_id=f"{r.country_code}:{r.hashtag_id}", community=str(r.country_code),
                       metrics=dict(rank=int(r.rank), publish_count=int(r.publish_count), video_views=int(r.video_views),
                                    window_days=int(r.window_days), is_promoted=int(r.is_promoted)),
                       provenance=dict(provenance, industry=str(r.industry)), availability="assumed")
