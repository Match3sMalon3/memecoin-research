-- 30 Nov 2026: add real SOL reserve (r3), seq and fees to the 15 Oct curve table, from upstream revision
-- d4ff21cdb4c4b7b247ec6d631a33a2f18609f4f7 (whose landed rows equal our preserved copy on all 12 shared columns).
-- Key: every shared column of a landed curve row. Output keeps paths.parquet's rows and order.
COPY (
  WITH u AS (
    SELECT slot, idx, mint, wallet, side, sol_lamports, r1, r2, r3, seq, fee_lamports, tip_lamports,
           row_number() OVER (PARTITION BY slot, idx, mint, wallet, side, sol_lamports, r1, r2 ORDER BY seq) AS k
    FROM read_parquet('up*.parquet') WHERE venue = 'curve' AND NOT failed),
  p AS (
    SELECT *, row_number() OVER (PARTITION BY slot, idx, mint, w, is_buy, sol, R1, R2 ORDER BY ts) AS k, row_number() OVER () AS rn
    FROM read_parquet('/home/claude/kol/paths.parquet'))
  SELECT p.mint, p.ts, p.slot, p.idx, u.seq, p.w, p.is_buy, p.sol, p.R1, p.R2, u.r3 / 1e9 AS R3, p.age, p.launch_ts, p.is_dev,
         u.fee_lamports, u.tip_lamports
  FROM p LEFT JOIN u ON u.slot = p.slot AND u.idx = p.idx AND u.mint = p.mint AND u.wallet = p.w
                    AND (u.side = 'buy') = p.is_buy AND u.sol_lamports / 1e9 = p.sol AND u.r1 / 1e9 = p.R1 AND u.r2 / 1e6 = p.R2 AND u.k = p.k
  ORDER BY p.rn
) TO '/home/claude/upstream_r3/paths_r3.parquet' (FORMAT parquet);
