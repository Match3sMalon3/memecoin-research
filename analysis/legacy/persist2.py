import duckdb, numpy as np, pandas as pd
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'")
base="NOT is_creator AND top_creator_share<=0.1 AND f_launch<=0.2"
def run(label, where, metric='net'):
    df=c.sql(f"""
    SELECT a.w, a.{metric}/a.vol r1, b.{metric}/b.vol r2, a.{metric} n1, b.{metric} n2, a.n c1, b.n c2, a.vol/a.n s1
    FROM half a JOIN half b ON a.w=b.w AND a.h=1 AND b.h=2
    JOIN wl2 ON wl2.w=a.w JOIN acct ON acct.w=a.w
    WHERE a.n>=30 AND b.n>=30 AND a.vol/a.n>=0.05 AND b.vol/b.n>=0.05 AND {where}""").df()
    n=len(df)
    rho=df[['r1','r2']].rank().corr().iloc[0,1]
    df['q']=pd.qcut(df.r1.rank(method='first'),5,labels=[1,2,3,4,5])
    top=df[df.q==5]; rest=df[df.q!=5]
    print(f"\n=== {label} [{metric}]: wallets={n}  rank corr={rho:.3f} (noise ~±{2/np.sqrt(n):.3f})")
    print(f"  profitable H1 {(df.n1>0).mean():.1%} | H2 {(df.n2>0).mean():.1%} | both {((df.n1>0)&(df.n2>0)).mean():.1%} (if independent {(df.n1>0).mean()*(df.n2>0).mean():.1%})")
    print(f"  H1 winners (n={(df.n1>0).sum()}): H2 profitable {(df[df.n1>0].n2>0).mean():.1%}, H2 total {df[df.n1>0].n2.sum():.0f} SOL, median H2 ROI {df[df.n1>0].r2.median():.3f}")
    print(f"  H1 losers: H2 profitable {(df[df.n1<=0].n2>0).mean():.1%}")
    g=df.groupby('q',observed=True).agg(H1_roi=('r1','median'),H2_roi=('r2','median'),H2_prof=('n2',lambda s:(s>0).mean()),H2_sum=('n2','sum'),size=('s1','median'),n=('w','size'))
    print(g.round(3).to_string())
    return df
for m in ['gross','net']:
    run("Clean records + insider filters, no dust","ex<0.02 AND so<0.02 AND "+base, m)
run("All eligible, no dust (contrast)","TRUE",'net')
