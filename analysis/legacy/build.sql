CREATE OR REPLACE TABLE tk AS SELECT * FROM 'tokens.parquet';
CREATE OR REPLACE TABLE nullmint AS SELECT DISTINCT mint FROM 'data/t*.parquet' WHERE price_sol IS NULL OR sol_amount IS NULL;
CREATE OR REPLACE TABLE clean AS
SELECT t.mint, user_wallet w, event_time ts, seconds_since_launch sl, is_buy, sol_amount sol,
  CASE WHEN sol_amount/(token_amount*price_sol) NOT BETWEEN 0.01 AND 100 THEN sol_amount/price_sol ELSE token_amount END tok,
  price_sol px, market_cap_sol mc
FROM 'data/t*.parquet' t JOIN tk USING(mint)
WHERE t.mint NOT IN (SELECT mint FROM nullmint) AND sol_amount>0 AND price_sol>0
  AND tk.detected_at < TIMESTAMPTZ '2026-07-12 17:00:00+02'
  AND NOT (tk.detected_at >= TIMESTAMPTZ '2026-07-01 00:00:00+02' AND tk.detected_at < TIMESTAMPTZ '2026-07-04 00:00:00+02')
  AND NOT coalesce(tk.top10_pct_suspect,false);
CREATE OR REPLACE TABLE lastpx AS SELECT mint, arg_max(px, ts) last_px, max(mc) peak_mc FROM clean GROUP BY 1;
CREATE OR REPLACE TABLE pos AS
SELECT w, mint, count(*) FILTER (is_buy) nb, count(*) FILTER (NOT is_buy) ns,
  coalesce(sum(sol) FILTER (is_buy),0) buy_sol, coalesce(sum(tok) FILTER (is_buy),0) buy_tok,
  coalesce(sum(sol) FILTER (NOT is_buy),0) sell_sol, coalesce(sum(tok) FILTER (NOT is_buy),0) sell_tok,
  min(ts) FILTER (is_buy) t_buy, min(sl) FILTER (is_buy) sl_buy, max(ts) FILTER (NOT is_buy) t_sell,
  min(mc) FILTER (is_buy) mc_buy
FROM clean GROUP BY 1,2;
CREATE OR REPLACE TABLE p AS
SELECT pos.*, tk.creator, tk.detected_at, tk.graduated_at IS NOT NULL grad, l.last_px,
  least(sell_tok, buy_tok) matched,
  CASE WHEN sell_tok>buy_tok THEN sell_sol*buy_tok/sell_tok ELSE sell_sol END proceeds,
  greatest(buy_tok-sell_tok,0)*l.last_px held_val,
  epoch(t_sell)-epoch(t_buy) hold_s
FROM pos JOIN tk USING(mint) JOIN lastpx l USING(mint);
ALTER TABLE p ADD COLUMN pnl DOUBLE; UPDATE p SET pnl = proceeds + held_val - buy_sol WHERE buy_tok>0;
ALTER TABLE p ADD COLUMN pnl_net DOUBLE; UPDATE p SET pnl_net = pnl - 0.01*(buy_sol+proceeds) - 0.001*(nb+ns) WHERE buy_tok>0;
