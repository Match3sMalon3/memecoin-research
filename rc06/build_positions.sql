-- RC06-A positions (spec v1). Inputs: upstream rows at revision d4ff21c (up*.parquet), launches, completions, pool states.
PRAGMA disable_progress_bar; PRAGMA memory_limit='5GB'; PRAGMA threads=2;
CREATE TEMP TABLE coins AS
  SELECT l.mint, l.ts AS launch_ts, l.slot AS launch_slot, l.creator, l.payer, (l.ts % 86400) // 3600 AS hour,
         CASE WHEN (l.ts % 86400) // 3600 < 10 THEN 1 ELSE 2 END AS period
  FROM read_parquet('/home/claude/kol/oct/launches.parquet') l
  WHERE l.quote_mint = 'So11111111111111111111111111111111111111112' AND (l.ts % 86400) // 3600 < 20
    AND l.mint IN (SELECT DISTINCT mint FROM read_parquet('/home/claude/kol/paths.parquet'));
CREATE TEMP TABLE tr AS
  SELECT u.mint, u.wallet, u.venue, u.side, u.ts, u.slot, u.idx, u.seq, u.sol_lamports / 1e9 AS sol, u.token_amount / 1e6 AS tok,
         (coalesce(u.fee_lamports, 0) + coalesce(u.tip_lamports, 0)) / 1e9 AS txc, u.failed, u.r1, u.r2, u.r3
  FROM read_parquet('/home/claude/upstream_r3/up*.parquet') u JOIN coins c USING (mint)
  WHERE u.wallet <> 'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'
    AND (u.venue = 'curve' OR (u.venue = 'pumpswap' AND u.migration_pool));
-- end-of-day executable value per token held: curve last state (if not graduated) or last pool state
CREATE TEMP TABLE last_curve AS
  SELECT mint, arg_max(r1, (slot, idx, seq)) / 1e9 AS R1, arg_max(r2, (slot, idx, seq)) / 1e6 AS R2, arg_max(r3, (slot, idx, seq)) / 1e9 AS R3
  FROM read_parquet('/home/claude/upstream_r3/up*.parquet') WHERE venue = 'curve' AND NOT failed GROUP BY mint;
CREATE TEMP TABLE last_pool AS
  SELECT mint, arg_max(coin_res, (slot, idx, seq)) / 1e6 AS C, arg_max(quote_res, (slot, idx, seq)) / 1e9 AS Q
  FROM read_parquet('/home/claude/upstream_r3/pool_states.parquet') GROUP BY mint;
COPY (
  SELECT t.wallet, t.mint, c.period, c.hour,
         sum(CASE WHEN NOT failed AND side = 'buy' THEN sol * 1.0125 ELSE 0 END) AS buy_paid,
         sum(CASE WHEN NOT failed AND side = 'sell' THEN sol * (1 - 0.0125) ELSE 0 END) AS sell_recv,
         sum(CASE WHEN NOT failed AND side = 'buy' THEN tok ELSE 0 END) AS tok_bought,
         sum(CASE WHEN NOT failed AND side = 'sell' THEN tok ELSE 0 END) AS tok_sold,
         sum(CASE WHEN NOT failed THEN txc ELSE 0 END) AS landed_txc,
         sum(CASE WHEN failed THEN txc ELSE 0 END) AS failed_txc,
         count(*) FILTER (WHERE failed) AS failed_attempts,
         count(*) FILTER (WHERE NOT failed) AS landed_trades,
         sum(CASE WHEN NOT failed AND side = 'buy' THEN sol * 0.0125 ELSE 0 END) + sum(CASE WHEN NOT failed AND side = 'sell' THEN sol * 0.0125 ELSE 0 END) AS protocol_fees,
         min(CASE WHEN NOT failed AND side = 'buy' THEN t.ts END) - c.launch_ts AS first_buy_age,
         min(CASE WHEN NOT failed AND side = 'buy' THEN t.slot END) = c.launch_slot AS bought_in_launch_block,
         bool_or(t.wallet = c.creator OR t.wallet = c.payer) AS is_creator_position,
         any_value(lc.R1) AS R1, any_value(lc.R2) AS R2, any_value(lc.R3) AS R3, any_value(lp.C) AS PC, any_value(lp.Q) AS PQ
  FROM tr t JOIN coins c USING (mint) LEFT JOIN last_curve lc USING (mint) LEFT JOIN last_pool lp USING (mint)
  GROUP BY t.wallet, t.mint, c.period, c.hour, c.launch_ts, c.launch_slot
) TO '/home/claude/memecoin-research/rc06/positions.parquet' (FORMAT parquet);
COPY (SELECT DISTINCT creator AS wallet FROM coins UNION SELECT DISTINCT payer FROM coins
      UNION SELECT DISTINCT creator FROM read_parquet('/home/claude/kol/oct/launches.parquet')
      UNION SELECT DISTINCT payer FROM read_parquet('/home/claude/kol/oct/launches.parquet'))
  TO '/home/claude/memecoin-research/rc06/creator_wallets.parquet' (FORMAT parquet);
COPY (SELECT mint, wallet, min(slot) AS first_buy_slot FROM tr WHERE NOT failed AND side = 'buy' AND venue = 'curve' GROUP BY 1, 2)
  TO '/home/claude/memecoin-research/rc06/first_buys.parquet' (FORMAT parquet);
