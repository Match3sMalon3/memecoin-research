import duckdb
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'; PRAGMA temp_directory='/home/claude/kol/tmp'")
c.execute("""
CREATE OR REPLACE TABLE gb AS SELECT cl.mint, cl.w, cl.ts, g FROM clean cl JOIN grp ON grp.w=cl.w WHERE cl.is_buy AND g<>'mixed';
CREATE OR REPLACE TABLE allbuys AS SELECT mint, w, ts FROM clean WHERE is_buy AND mint IN (SELECT DISTINCT mint FROM gb);
CREATE OR REPLACE TABLE pairs AS
SELECT gb.g, gb.w, a.w other, count(DISTINCT gb.mint) tokens
FROM gb JOIN allbuys a ON a.mint=gb.mint AND a.w<>gb.w AND a.ts BETWEEN gb.ts - INTERVAL 2 SECOND AND gb.ts + INTERVAL 2 SECOND
GROUP BY 1,2,3;
""")
print(c.sql("""
SELECT g, count(DISTINCT w) wallets,
 count(DISTINCT w) FILTER (tokens>=5) has_partner_5plus_tokens,
 count(DISTINCT w) FILTER (tokens>=10) has_partner_10plus,
 count(DISTINCT w) FILTER (tokens>=25) has_partner_25plus
FROM (SELECT g, w, max(tokens) tokens FROM pairs GROUP BY 1,2) GROUP BY 1"""))
print("partner co-buy counts relative to each wallet's own number of tokens traded, persistent winners:")
print(c.sql("""
WITH t AS (SELECT w, count(DISTINCT mint) nt FROM gb GROUP BY 1),
 m AS (SELECT g, w, max(tokens) mx, arg_max(other,tokens) partner FROM pairs GROUP BY 1,2)
SELECT g, round(quantile_cont(mx::DOUBLE/nt,[0.5,0.75,0.9]),3) partner_share_q, count(*) FILTER (mx::DOUBLE/nt>=0.25) share_25pct_plus
FROM m JOIN t USING(w) GROUP BY 1"""))
print(c.sql("""SELECT count(*) winner_pairs_linking_two_winners FROM pairs p JOIN grp g2 ON g2.w=p.other AND g2.g='persistent_winner' WHERE p.g='persistent_winner' AND tokens>=5"""))
