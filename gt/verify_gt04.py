from fractions import Fraction as F
from itertools import product
from time import process_time
import json
start=process_time()
p,q,a,b=F(1,20),F(4,5),F(5),F(4,5)
# In/out payoffs are joint-mass-weighted (not conditional). Own low/high signal index s.
def verify(t,d,u):
    g=t*q+(1-t)*u; h=t*(1-q)+(1-t)*u
    cells=[]
    for s,f in product((0,1),repeat=2):
        cells.append(p*(q if s else 1-q)*(g if f else 1-g)*(a-d*f)-(1-p)*(1-q if s else q)*(h if f else 1-h)*b)
    # Independent enumeration integrates hidden fast type and private signals directly.
    obs={k:F(0) for k in product((0,1),repeat=4)}
    blind={k:F(0) for k in product((0,1),repeat=2)}
    fast=F(0)
    for G,typ,s,fs,f in product((0,1),repeat=5):
        mass=(p if G else 1-p)*(t if typ else 1-t)*(q if s==G else 1-q)*(q if fs==G else 1-q)
        mass*=F(int(f==fs)) if typ else (u if f else 1-u)
        pay=a-d*f if G else -b
        fast+=mass*f*(a if G else -b)
        for k in obs:obs[k]+=mass*k[2*s+f]*pay
        for k in blind:blind[k]+=mass*k[s]*pay
    vo=sum(max(F(0),v) for v in cells)
    vb=sum(max(F(0),sum(cells[i:i+2])) for i in (0,2))
    assert vo==max(obs.values()) and vb==max(blind.values()) and vo>=vb>=0
    assert fast==p*g*a-(1-p)*h*b
    assert cells[0]<=0 and cells[1]<=0
    if u==1:
        hin=F('.048')-F('.04')*d+(F('.0816')+F('.008')*d)*t
        hout=-F('.0816')*t
    elif u==F(1,2):
        hin=F('.024')-F('.02')*d+(F('.1056')-F('.012')*d)*t
        hout=F('.024')-F('.1056')*t
    else:raise ValueError(u)
    assert cells[2:]==[hout,hin]
    assert vo==max(0,hin)+max(0,hout)
    assert vb==max(0,hin+hout)
    assert vo-vb==(min(abs(hin),abs(hout)) if hin*hout<0 else 0)
    return dict(t=float(t),delta=float(d),u=float(u),observed=float(vo),blind=float(vb),observation_value=float(vo-vb),fast=float(fast),policy=''.join(str(int(v>0)) for v in cells))
# Deterministic grid fixed for numerical verification, no selection or tuning.
rows=[verify(F(t,20),F(d,10),u) for u in (F(1),F(1,2)) for t in range(21) for d in range(51)]
assert verify(F(1),F('2.55'),F(1))['observed']==.048
assert verify(F(0),F(3),F(1,2))['observation_value']==.024
assert verify(F(1,3),F(3),F(1,2))['observed']==0
assert verify(F(3,4),F(3),F(1,2))['observed']==.0162
assert verify(F(5,22),F('2.112'),F(1,2))['observed']==0
assert verify(F(15,29),F(3),F(1,2))['observed']==0
examples=[verify(F(t,4),F(d),u) for u in (F(1),F(1,2)) for d in (0,1,2,3,5) for t in range(5)]
print(json.dumps(dict(grid_checks=len(rows),examples=examples,cpu_seconds=process_time()-start),indent=2))
