CREATE OR REPLACE TABLE ol AS SELECT mint, creator, payer, ts launch_ts, slot launch_slot FROM 'oct/launches.parquet'
  WHERE quote_mint='So11111111111111111111111111111111111111112' AND ts < epoch(TIMESTAMPTZ '2026-10-15 20:00:00+00');
CREATE OR REPLACE TABLE ot AS SELECT t.mint, t.wallet w, t.ts, t.slot, t.idx, t.side='buy' is_buy, t.sol_lamports/1e9 sol, t.token_amount/1e6 tok, t.venue,
  t.ts - ol.launch_ts age, t.slot=ol.launch_slot same_slot
  FROM 'oct/d*.parquet' t JOIN ol USING(mint) WHERE t.sol_lamports IS NOT NULL AND t.token_amount>0 AND t.mint NOT IN (SELECT DISTINCT mint FROM 'oct/d*.parquet' WHERE venue='pumpswap');
CREATE OR REPLACE TABLE olast AS SELECT mint, arg_max(sol/tok, (ts,slot,idx)) last_px FROM ot GROUP BY 1;
CREATE OR REPLACE TABLE opos AS SELECT w, mint, count(*) FILTER (is_buy) nb, count(*) FILTER (NOT is_buy) ns,
  coalesce(sum(sol) FILTER (is_buy),0) buy_sol, coalesce(sum(tok) FILTER (is_buy),0) buy_tok,
  coalesce(sum(sol) FILTER (NOT is_buy),0) sell_sol, coalesce(sum(tok) FILTER (NOT is_buy),0) sell_tok,
  min(ts) FILTER (is_buy) t_buy, min(age) FILTER (is_buy) age_buy, bool_or(same_slot AND is_buy) launch_slot_buy
  FROM ot GROUP BY 1,2;
CREATE OR REPLACE TABLE op AS SELECT opos.*, l.last_px,
  CASE WHEN sell_tok>buy_tok THEN sell_sol*buy_tok/sell_tok ELSE sell_sol END proceeds,
  greatest(buy_tok-sell_tok,0)*l.last_px held_val
  FROM opos JOIN olast l USING(mint) WHERE buy_tok>0;
ALTER TABLE op ADD COLUMN pnl DOUBLE; UPDATE op SET pnl=proceeds+held_val-buy_sol;
ALTER TABLE op ADD COLUMN net DOUBLE; UPDATE op SET net=pnl-0.0125*(buy_sol+proceeds)-0.001*(nb+ns);
CREATE OR REPLACE TABLE ow AS SELECT w, count(*) npos, sum(buy_sol) vol, sum(net) net, sum(pnl) gross,
  avg((sell_tok>1.02*buy_tok)::int) ex, avg(launch_slot_buy::int) f_launchslot, avg((age_buy<=60)::int) f_first_min,
  median(buy_sol) med_size, avg((net>0)::int) wr,
  count(*) FILTER (t_buy < epoch(TIMESTAMPTZ '2026-10-15 10:00:00+00')) n1, count(*) FILTER (t_buy >= epoch(TIMESTAMPTZ '2026-10-15 10:00:00+00')) n2,
  sum(net) FILTER (t_buy < epoch(TIMESTAMPTZ '2026-10-15 10:00:00+00')) net1, sum(net) FILTER (t_buy >= epoch(TIMESTAMPTZ '2026-10-15 10:00:00+00')) net2,
  sum(buy_sol) FILTER (t_buy < epoch(TIMESTAMPTZ '2026-10-15 10:00:00+00')) vol1, sum(buy_sol) FILTER (t_buy >= epoch(TIMESTAMPTZ '2026-10-15 10:00:00+00')) vol2,
  w IN (SELECT creator FROM ol UNION SELECT payer FROM ol) is_creator
  FROM op GROUP BY 1;
