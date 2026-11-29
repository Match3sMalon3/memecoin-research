-- Curve completion (graduation) events, 15 Oct 2026, from upstream events table. Used by RC01 v1.1 (D09 fix).
COPY (SELECT a AS mint, min(slot) AS complete_slot, min(ts) AS complete_ts
      FROM read_parquet('oct/events.parquet') WHERE kind = 'complete' GROUP BY a)
TO 'completions.parquet' (FORMAT parquet);
