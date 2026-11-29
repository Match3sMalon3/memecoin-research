import duckdb
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'")
base="NOT is_creator AND top_creator_share<=0.1 AND f_launch<=0.2 AND ex<0.02 AND so<0.02"
c.execute(f"""CREATE OR REPLACE TABLE h1w AS SELECT a.w FROM half a JOIN half b ON a.w=b.w AND a.h=1 AND b.h=2 JOIN wl2 ON wl2.w=a.w JOIN acct ON acct.w=a.w
WHERE a.n>=30 AND b.n>=30 AND a.vol/a.n>=0.05 AND b.vol/b.n>=0.05 AND {base} AND a.net>0""")
print("Second-half results of first-half winners under different cost assumptions (fee per side, cost per transaction):")
for fee,tx in [(0.0,0.0),(0.01,0.001),(0.0125,0.003),(0.0125,0.005),(0.015,0.01)]:
    print(c.sql(f"""SELECT {fee} fee_side, {tx} sol_per_tx, count(DISTINCT p.w) wallets,
      round(avg(prof)::DOUBLE,3) share_profitable, round(median(s),2) median_wallet_sol, round(sum(s),0) total_sol, round(sum(s)/sum(v),4) roi
      FROM (SELECT p.w, sum(pnl - {fee}*(buy_sol+proceeds) - {tx}*(nb+ns)) s, sum(buy_sol) v, (sum(pnl - {fee}*(buy_sol+proceeds) - {tx}*(nb+ns))>0)::int prof
            FROM p JOIN h1w USING(w) WHERE buy_tok>0 AND detected_at >= TIMESTAMPTZ '2026-06-25 00:00:00+02' GROUP BY 1) p""").fetchall())
# spot check one position by hand
w,m=c.sql("SELECT p.w, mint FROM p JOIN h1w USING(w) WHERE buy_tok>0 AND ns>=2 AND nb>=2 ORDER BY hash(p.w||mint) LIMIT 1").fetchone()
rows=c.sql(f"SELECT ts, is_buy, sol, tok, px FROM clean WHERE w='{w}' AND mint='{m}' ORDER BY ts").fetchall()
b=sum(r[2] for r in rows if r[1]); bt=sum(r[3] for r in rows if r[1]); s=sum(r[2] for r in rows if not r[1]); st=sum(r[3] for r in rows if not r[1])
last=c.sql(f"SELECT last_px FROM lastpx WHERE mint='{m}'").fetchone()[0]
hand=(s*min(1,bt/st) if st else 0)+max(bt-st,0)*last-b
print("spot check:",len(rows),"trades; by hand",round(hand,5),"| table",c.sql(f"SELECT round(pnl,5) FROM p WHERE w='{w}' AND mint='{m}'").fetchone())
