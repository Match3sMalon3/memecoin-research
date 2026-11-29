CREATE OR REPLACE TABLE creators AS SELECT DISTINCT creator w FROM tk WHERE creator IS NOT NULL;
CREATE OR REPLACE TABLE wc AS
SELECT w, creator, count(*) n FROM p WHERE buy_tok>0 AND creator<>w GROUP BY 1,2;
CREATE OR REPLACE TABLE wl AS
SELECT p.w,
 count(*) FILTER (buy_tok>0) npos,
 count(*) FILTER (buy_tok=0) nsellonly,
 count(*) FILTER (buy_tok>0 AND detected_at <  TIMESTAMPTZ '2026-06-23 00:00:00+02') n1,
 count(*) FILTER (buy_tok>0 AND detected_at >= TIMESTAMPTZ '2026-06-25 00:00:00+02') n2,
 avg((sl_buy<=2)::int) FILTER (buy_tok>0) f_launch,
 median(hold_s) FILTER (buy_tok>0) med_hold,
 sum(buy_sol) vol, sum(pnl_net) net, sum(pnl) gross,
 sum(sell_sol) FILTER (buy_tok=0) sellonly_sol,
 avg(buy_sol) FILTER (buy_tok>0) avg_size
FROM p GROUP BY 1;
CREATE OR REPLACE TABLE wl2 AS
SELECT wl.*, w IN (SELECT w FROM creators) is_creator,
  coalesce((SELECT max(n) FROM wc WHERE wc.w=wl.w),0)::DOUBLE/greatest(npos,1) top_creator_share
FROM wl;
