import duckdb
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'; PRAGMA temp_directory='/home/claude/kol/tmp'")
c.execute("""
CREATE OR REPLACE TABLE fb AS
SELECT * FROM (SELECT cl.mint, cl.w, cl.ts, g, row_number() OVER (PARTITION BY g ORDER BY hash(cl.w||cl.mint||cl.ts::VARCHAR)) r
  FROM clean cl JOIN grp ON grp.w=cl.w WHERE cl.is_buy AND g<>'mixed') WHERE r<=15000;
CREATE OR REPLACE TABLE ctx AS SELECT mint, w, ts, is_buy, sol FROM clean WHERE mint IN (SELECT mint FROM fb);
""")
print(c.sql("""
SELECT g, count(DISTINCT (fb.w,fb.mint,fb.ts)) buys,
 round(count(*) FILTER (x.is_buy AND x.ts>fb.ts)::DOUBLE / count(DISTINCT (fb.w,fb.mint,fb.ts)),2) other_buys_next10s,
 round(count(*) FILTER (x.is_buy AND x.ts<fb.ts)::DOUBLE / count(DISTINCT (fb.w,fb.mint,fb.ts)),2) other_buys_prev10s,
 round(sum(x.sol) FILTER (x.is_buy AND x.ts>fb.ts) / count(DISTINCT (fb.w,fb.mint,fb.ts)),3) buy_sol_next10s,
 round(sum(x.sol) FILTER (x.is_buy AND x.ts<fb.ts) / count(DISTINCT (fb.w,fb.mint,fb.ts)),3) buy_sol_prev10s
FROM fb JOIN ctx x ON x.mint=fb.mint AND x.w<>fb.w AND x.ts BETWEEN fb.ts - INTERVAL 10 SECOND AND fb.ts + INTERVAL 10 SECOND
GROUP BY 1 ORDER BY 1"""))
