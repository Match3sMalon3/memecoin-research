import duckdb, pandas as pd
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'; PRAGMA temp_directory='/home/claude/kol/tmp'")
base="NOT is_creator AND top_creator_share<=0.1 AND f_launch<=0.2 AND ex<0.02 AND so<0.02"
c.execute(f"""CREATE OR REPLACE TABLE grp AS
SELECT a.w, CASE WHEN a.net>0 AND b.net>0 THEN 'persistent_winner' WHEN a.net<=0 AND b.net<=0 THEN 'persistent_loser' ELSE 'mixed' END g
FROM half a JOIN half b ON a.w=b.w AND a.h=1 AND b.h=2 JOIN wl2 ON wl2.w=a.w JOIN acct ON acct.w=a.w
WHERE a.n>=30 AND b.n>=30 AND a.vol/a.n>=0.05 AND b.vol/b.n>=0.05 AND {base}""")
print(c.sql("SELECT g, count(*) FROM grp GROUP BY 1"))
print(c.sql("""
SELECT g, count(DISTINCT p.w) wallets, count(*) positions,
 round(median(npos_w),0) positions_per_wallet,
 round(median(sl_buy),1) entry_sec_after_launch_med,
 round(avg((sl_buy<=10)::int),3) entry_within_10s,
 round(avg((sl_buy<=60)::int),3) entry_within_1m,
 round(median(mc_buy),1) entry_mcap_sol_med,
 round(median(hold_s),0) hold_s_med,
 round(avg((hold_s<=60)::int),3) held_under_1m,
 round(median(buy_sol),3) size_med,
 round(avg((nb>1)::int),3) adds_to_position,
 round(avg((ns>1)::int),3) scales_out,
 round(avg((sell_tok<0.98*buy_tok)::int),3) left_unsold,
 round(avg(grad::int),4) token_graduated,
 round(avg((pnl_net>0)::int),3) win_rate,
 round(median(pnl_net/buy_sol) FILTER (pnl_net>0),3) med_win_roi,
 round(median(pnl_net/buy_sol) FILTER (pnl_net<=0),3) med_loss_roi
FROM p JOIN grp ON grp.w=p.w JOIN (SELECT w, count(*) npos_w FROM p WHERE buy_tok>0 GROUP BY 1) x ON x.w=p.w
WHERE buy_tok>0 GROUP BY 1 ORDER BY 1""").df().T.to_string())
# profit concentration: share of each wallet's total profit from its top 5% positions
print(c.sql("""
WITH r AS (SELECT p.w, g, pnl_net, row_number() OVER (PARTITION BY p.w ORDER BY pnl_net DESC) rk, count(*) OVER (PARTITION BY p.w) n FROM p JOIN grp ON grp.w=p.w WHERE buy_tok>0)
SELECT g, median(top5/tot) top5pct_share_of_profit, median(ex_top/greatest(abs(tot),1e-9)) FROM (
 SELECT w, g, sum(pnl_net) tot, sum(pnl_net) FILTER (rk<=greatest(1,n*0.05)) top5, sum(pnl_net) FILTER (rk>greatest(1,n*0.05)) ex_top FROM r GROUP BY 1,2) WHERE g='persistent_winner' GROUP BY 1"""))
