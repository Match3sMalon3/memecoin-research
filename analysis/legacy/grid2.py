import pickle, itertools, numpy as np, pandas as pd, sim
from sim import *
toks=pickle.load(open('toks.pkl','rb'))

AGES=[(0,30),(30,120),(120,600),(600,3600)]; FMIN=[0.5,2,5]
rows=[]
for lat in [0,1,2,4]:
    sim.LAT=lat
    for (amin,amax),fmin,rising,nodev in itertools.product(AGES,FMIN,[False,True],[False,True]):
        ent=sim.entries(toks,amin,amax,fmin,rising,nodev)
        if not ent: continue
        hrs=np.array([t['hour'] for t,_ in ent])
        for fee in [0.0,0.0125]:
            res,_=sim.exits(ent,fee)
            for a,b,c in itertools.product(range(5),range(5),range(5)):
                r=res[:,a,b,c]
                rows.append(dict(lat=lat,age=f'{amin}-{amax}s',fmin=fmin,rising=rising,nodev=nodev,SL=SLS[a],TP=TPS[b],TS=TSS[c],fee=fee,
                    **{f'n_{h}':(hrs==h).sum() for h in range(20)}, **{f'net_{h}':r[hrs==h].sum() for h in range(20)}))
    print('lat',lat,'done',flush=True)
pd.DataFrame(rows).to_parquet('grid3.parquet')
