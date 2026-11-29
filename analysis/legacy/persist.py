import duckdb, numpy as np
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'; PRAGMA temp_directory='/home/claude/kol/tmp'")
c.execute("""
CREATE OR REPLACE TABLE acct AS SELECT w, avg((sell_tok>1.02*buy_tok)::int) FILTER (buy_tok>0) ex,
  count(*) FILTER (buy_tok=0)::DOUBLE/greatest(count(*) FILTER (buy_tok>0),1) so FROM p GROUP BY 1;
CREATE OR REPLACE TABLE half AS
SELECT w, CASE WHEN detected_at < TIMESTAMPTZ '2026-06-23 00:00:00+02' THEN 1 WHEN detected_at >= TIMESTAMPTZ '2026-06-25 00:00:00+02' THEN 2 END h,
  count(*) n, sum(buy_sol) vol, sum(pnl_net) net, sum(pnl) gross, avg((pnl_net>0)::int) wr,
  sum(pnl_net) FILTER (NOT grad) net_ng, sum(buy_sol) FILTER (NOT grad) vol_ng
FROM p WHERE buy_tok>0 GROUP BY 1,2 HAVING h IS NOT NULL;
""")
def run(label, where):
    df=c.sql(f"""
    SELECT a.w, a.net/a.vol r1, b.net/b.vol r2, a.net n1, b.net n2, a.wr wr1, b.wr wr2,
      a.net_ng/nullif(a.vol_ng,0) g1, b.net_ng/nullif(b.vol_ng,0) g2
    FROM half a JOIN half b ON a.w=b.w AND a.h=1 AND b.h=2
    JOIN wl2 ON wl2.w=a.w JOIN acct ON acct.w=a.w
    WHERE a.n>=30 AND b.n>=30 AND {where}""").df()
    n=len(df)
    if n<20: print(label,'n=',n); return
    rho=df[['r1','r2']].rank().corr().iloc[0,1]
    rho_ng=df[['g1','g2']].dropna().rank().corr().iloc[0,1]
    df['q']=pd.qcut(df.r1.rank(method='first'),5,labels=[1,2,3,4,5])
    print(f"\n=== {label}: wallets={n}  rank corr H1->H2 ROI={rho:.3f} (noise ~±{2/np.sqrt(n):.3f}); excluding graduated tokens={rho_ng:.3f}")
    print(f"  profitable in H1: {(df.n1>0).mean():.1%}  in H2: {(df.n2>0).mean():.1%}  in both: {((df.n1>0)&(df.n2>0)).mean():.1%} (independent would be {(df.n1>0).mean()*(df.n2>0).mean():.1%})")
    g=df.groupby('q',observed=True).agg(H1_roi=('r1','median'),H2_roi=('r2','median'),H2_profitable=('n2',lambda s:(s>0).mean()),n=('w','size'))
    print(g.round(3).to_string())
import pandas as pd
base="NOT is_creator AND top_creator_share<=0.1 AND f_launch<=0.2"
run("ALL eligible wallets (no filters)","TRUE")
run("Clean records only","ex<0.02 AND so<0.02")
run("Clean records + insider filters (creator, creator affinity, launch sniping)", "ex<0.02 AND so<0.02 AND "+base)
run("... and human-speed only (median hold >= 5s)", "ex<0.02 AND so<0.02 AND med_hold>=5 AND "+base)
run("Dirty records + insider filters (contrast)", "(ex>=0.05 OR so>=0.05) AND "+base)
