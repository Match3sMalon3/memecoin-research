"""RC01 v1.1 data build (adds curve completion slot). v1.0 in v1_0/.
RC01 data build from 15 Oct dev data (paths.parquet). Adds Mayhem-agent flag and non-agent buy flow."""
import numpy as np, pandas as pd, pickle, os
AGENT='BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'
df=pd.read_parquet(os.environ.get('PATHS_PARQUET','../data/derived/oct15/paths.parquet'),columns=['mint','ts','slot','idx','w','is_buy','sol','R1','R2','age','launch_ts','is_dev'])
comp=pd.read_parquet(os.environ.get('COMPLETIONS_PARQUET','../data/derived/oct15/completions.parquet')).set_index('mint')['complete_slot'].to_dict()
excl={'nonstandard_curve_R1<20':0}
toks=[]
for mint,g in df.groupby('mint',sort=False):
    if g.R1.iloc[0]<20: excl['nonstandard_curve_R1<20']+=1; continue
    ts=g.ts.to_numpy(float); buy=g.is_buy.to_numpy(); sol=g.sol.to_numpy(float); ag=(g.w.to_numpy()==AGENT)
    def flow(mask):
        cb=np.concatenate([[0],np.cumsum(np.where(mask,sol,0.0))]); n=np.arange(len(ts))+1
        i10=np.searchsorted(ts,ts-10,'right'); i20=np.searchsorted(ts,ts-20,'right')
        return cb[n]-cb[i10], cb[i10]-cb[i20]
    in10,prev10=flow(buy&~ag)
    devsold=np.maximum.accumulate((g.is_dev.to_numpy()&~buy).astype(np.int8)).astype(bool)
    toks.append(dict(mint=mint,ts=ts,slot=g.slot.to_numpy(np.int64),idx=g.idx.to_numpy(),buy=buy,sol=sol,agent=ag,
        R1=g.R1.to_numpy(float),R2=g.R2.to_numpy(float),age=g.age.to_numpy(float),in10=in10,prev10=prev10,devsold=devsold,
        hour=int((g.launch_ts.iloc[0]%86400)//3600),mayhem=bool(ag.any()),complete_slot=comp.get(mint)))
pickle.dump((toks,excl),open('toks_rc01.pkl','wb'))
print(len(toks),excl)
