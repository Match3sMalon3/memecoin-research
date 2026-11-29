import duckdb, pandas as pd, numpy as np
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'; PRAGMA temp_directory='/home/claude/kol/tmp'")
# co-buy edges for ALL 580 sample wallets (incl. mixed group)
base="NOT is_creator AND top_creator_share<=0.1 AND f_launch<=0.2 AND ex<0.02 AND so<0.02"
c.execute(f"""CREATE OR REPLACE TABLE samp AS SELECT a.w FROM half a JOIN half b ON a.w=b.w AND a.h=1 AND b.h=2 JOIN wl2 ON wl2.w=a.w JOIN acct ON acct.w=a.w
WHERE a.n>=30 AND b.n>=30 AND a.vol/a.n>=0.05 AND b.vol/b.n>=0.05 AND {base};
CREATE OR REPLACE TABLE sb AS SELECT mint, w, ts FROM clean WHERE is_buy AND w IN (SELECT w FROM samp);
CREATE OR REPLACE TABLE ab AS SELECT mint, w, ts FROM clean WHERE is_buy AND mint IN (SELECT DISTINCT mint FROM sb);
CREATE OR REPLACE TABLE e AS SELECT sb.w, ab.w other, count(DISTINCT sb.mint) tokens
 FROM sb JOIN ab ON ab.mint=sb.mint AND ab.w<>sb.w AND ab.ts BETWEEN sb.ts - INTERVAL 2 SECOND AND sb.ts + INTERVAL 2 SECOND GROUP BY 1,2 HAVING count(DISTINCT sb.mint)>=20;
CREATE OR REPLACE TABLE e2 AS SELECT e.*, e.tokens::DOUBLE/least(a.nt,b.nt) ov FROM e JOIN ntok a ON a.w=e.w JOIN ntok b ON b.w=e.other WHERE e.tokens::DOUBLE/least(a.nt,b.nt)>=0.5;""")
edges=c.sql("SELECT w, other FROM e2").fetchall()
par={}
def f(x):
    par.setdefault(x,x)
    while par[x]!=x: par[x]=par[par[x]]; x=par[x]
    return x
for a,b in edges: par[f(a)]=f(b)
samp=[r[0] for r in c.sql("SELECT w FROM samp").fetchall()]
for w in samp: f(w)
cl=pd.DataFrame({'w':list(par)}); cl['cid']=cl.w.map(f)
c.register('cl',cl); c.execute("CREATE OR REPLACE TABLE clu AS SELECT * FROM cl")
# taint: any member (inside or outside sample) is creator / sniper / creator-affine / receives unbought tokens
c.execute("""CREATE OR REPLACE TABLE taint AS SELECT cid, count(*) members,
 max((coalesce(is_creator,false) OR coalesce(f_launch,0)>0.2 OR coalesce(top_creator_share,0)>0.1 OR coalesce(so,0)>=0.05)::int) tainted
 FROM clu LEFT JOIN wl2 USING(w) LEFT JOIN acct USING(w) GROUP BY 1""")
df=c.sql("""SELECT clu.cid, any_value(t.tainted) tainted, any_value(t.members) members, count(*) samp_members,
 sum(a.net) n1, sum(b.net) n2, sum(a.net)/sum(a.vol) r1, sum(b.net)/sum(b.vol) r2
 FROM samp JOIN clu USING(w) JOIN taint t USING(cid) JOIN half a ON a.w=samp.w AND a.h=1 JOIN half b ON b.w=samp.w AND b.h=2 GROUP BY 1""").df()
print(f"580 sample wallets -> {len(df)} independent clusters; multi-wallet clusters: {(df.members>1).sum()} ; tainted clusters: {df.tainted.sum()}")
for lab,d in [("All clusters",df),("Untainted clusters",df[df.tainted==0]),("Untainted single wallets (no twin at all)",df[(df.tainted==0)&(df.members==1)]),("Multi-wallet or tainted clusters",df[(df.tainted==1)|(df.members>1)])]:
    rho=d[['r1','r2']].rank().corr().iloc[0,1]; w1=d[d.n1>0]; l1=d[d.n1<=0]
    print(f"\n{lab}: units={len(d)}  rank corr={rho:.3f} (noise ±{2/np.sqrt(len(d)):.3f})")
    print(f"  H1 winners {len(w1)}: {(w1.n2>0).mean():.0%} profitable in H2, median H2 {w1.n2.median():.2f} SOL, H2 ROI {w1.n2.sum()/ (w1.n2/w1.r2).sum():.3f}")
    print(f"  H1 losers {len(l1)}: {(l1.n2>0).mean():.0%} profitable in H2")
df.to_parquet('clusters_result.parquet')
