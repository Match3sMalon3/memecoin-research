import pickle, itertools, numpy as np, pandas as pd
from sim import *
toks=pickle.load(open('toks.pkl','rb'))
AGES=[(0,30),(30,120),(120,600),(600,3600)]; FMIN=[0.5,2,5]
rows=[]
for (amin,amax),fmin,rising,nodev in itertools.product(AGES,FMIN,[False,True],[False,True]):
    ent=entries(toks,amin,amax,fmin,rising,nodev)
    if not ent: continue
    for fee in [0.0,0.01,0.0125]:
        res,half=exits(ent,fee)
        for a,b,c in itertools.product(range(len(SLS)),range(len(TPS)),range(len(TSS))):
            r=res[:,a,b,c]
            d=dict(age=f'{amin}-{amax}s',fmin=fmin,rising=rising,nodev=nodev,SL=SLS[a],TP=TPS[b],TS=TSS[c],fee=fee)
            for h in (1,2):
                x=r[half==h]; d[f'n{h}']=len(x); d[f'net{h}']=x.sum(); d[f'wr{h}']=(x>0).mean() if len(x) else np.nan
            rows.append(d)
    print(amin,fmin,rising,nodev,len(ent),flush=True)
df=pd.DataFrame(rows); df['roi1']=df.net1/(df.n1*STAKE); df['roi2']=df.net2/(df.n2*STAKE)
df.to_parquet('grid.parquet'); print(len(df))
