-- Reconstruction (29 Nov) of paths.parquet, whose original build command was not saved (provenance defect P02).
-- Input: pumpdatafun/pump-fun-trades-sample data shards (landed trades) + launches, 2026-10-15.
COPY (
  SELECT t.mint, t.ts, t.slot, t.idx, t.wallet AS w, t.side='buy' AS is_buy, t.sol_lamports/1e9 AS sol, t.r1/1e9 AS R1, t.r2/1e6 AS R2,
         t.ts - l.ts AS age, l.ts AS launch_ts, (t.wallet = l.creator OR t.wallet = l.payer) AS is_dev
  FROM read_parquet('oct/d*.parquet') t
  JOIN read_parquet('oct/launches.parquet') l USING (mint)
  WHERE t.venue = 'curve' AND l.quote_mint = 'So11111111111111111111111111111111111111112'
    AND l.ts < epoch(TIMESTAMPTZ '2026-10-15 20:00:00+00')
  ORDER BY t.mint, t.slot, t.idx
) TO '/tmp/paths_rebuilt.parquet' (FORMAT parquet);
