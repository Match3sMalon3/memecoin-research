import numpy as np, pickle, json, sys
from multiprocessing import Pool
from rc01 import *
toks,_=pickle.load(open('toks_rc01.pkl','rb'))
def one(args):
    lat,seed=args
    rows=run(toks,lat,shuffle_rng=np.random.default_rng(seed))
    i2,i3,d2e,d3e,ev,od=select(rows)
    d2=np.mean([r['n2'][i2]-r['n1'] for r in od]); d3=np.mean([r['n3'][i3]-r['n1'] for r in od])
    return lat,seed,float(d2),float(d3)
if __name__=='__main__':
    N=int(sys.argv[1]); jobs=[(l,s) for l in (1,4) for s in range(N)]
    with Pool(4) as p: res=p.map(one,jobs)
    json.dump(res,open('null.json','w'))
