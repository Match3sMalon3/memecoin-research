import duckdb, pandas as pd, numpy as np
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'")
sol=pd.read_parquet('clusters_result.parquet'); c.register('cr',sol)
print("A. June-July wallets on 15 Oct (tokens launched that day):")
print(c.sql("""SELECT g, count(*) wallets_jun, count(ow.w) active_oct15, sum((ow.net>0)::int) profitable_oct15, round(sum(ow.net),1) net_sol, round(sum(ow.vol)) vol
 FROM grp LEFT JOIN ow ON ow.w=grp.w GROUP BY 1 ORDER BY 1"""))
print(c.sql("""SELECT count(*) clean_solo_winners, count(ow.w) active_oct15, sum((ow.net>0)::int) profitable, round(sum(ow.net),1) net_sol
 FROM clu JOIN cr USING(cid) LEFT JOIN ow ON ow.w=clu.w WHERE cr.tainted=0 AND cr.members=1 AND cr.n1>0 AND clu.w IN (SELECT w FROM samp)"""))
df=c.sql("""SELECT * FROM ow WHERE n1>=15 AND n2>=15 AND vol1/n1>=0.05 AND vol2/n2>=0.05 AND NOT is_creator AND f_launchslot<=0.2 AND ex<0.02""").df()
df['r1']=df.net1/df.vol1; df['r2']=df.net2/df.vol2
n=len(df); rho=df[['r1','r2']].rank().corr().iloc[0,1]
print(f"\nB. Within-day persistence, 15 Oct (launches 00-10h vs 10-20h UTC): wallets={n} rank corr={rho:.3f} (noise ±{2/np.sqrt(n):.3f})")
print(f"  morning winners {(df.net1>0).sum()}: {(df[df.net1>0].net2>0).mean():.0%} profitable in afternoon (ROI {df[df.net1>0].net2.sum()/df[df.net1>0].vol2.sum():.3f}); morning losers: {(df[df.net1<=0].net2>0).mean():.0%} (ROI {df[df.net1<=0].net2.sum()/df[df.net1<=0].vol2.sum():.3f})")
# C. profile measured in the morning -> afternoon result
f=c.sql("""SELECT w, count(*) n1, median(buy_sol) size1, avg((age_buy<=60)::int) firstmin1,
   median(net/buy_sol) FILTER (net<=0) medloss1
 FROM op WHERE t_buy < epoch(TIMESTAMPTZ '2026-10-15 10:00:00+00') GROUP BY 1""").df()
d=df[['w','net2','vol2','r2']].merge(f,on='w')
d['profile']=((d.size1>=0.4)&(d.firstmin1<=0.6)&(d.medloss1>=-0.15)).map({True:'matches winner profile',False:'does not match'})
print("\nC. June-July winner profile measured in the morning (median buy >=0.4 SOL, <=60% entries in first minute, median loss no worse than -15%):")
print(d.groupby('profile').agg(wallets=('w','size'),afternoon_profitable=('net2',lambda s:(s>0).mean()),afternoon_roi=('r2','median'),afternoon_net_sol=('net2','sum')).round(3).to_string())
for col,lab in [('size1','median buy size'),('firstmin1','share of entries in first minute'),('medloss1','median loss')]:
    d['q']=pd.qcut(d[col].rank(method='first'),4,labels=['Q1 low','Q2','Q3','Q4 high'])
    print(f"\n  afternoon results by morning {lab}:"); print(d.groupby('q',observed=True).agg(value=(col,'median'),profitable=('net2',lambda s:(s>0).mean()),median_roi=('r2','median'),n=('w','size')).round(3).to_string())
