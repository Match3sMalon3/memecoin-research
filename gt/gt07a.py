from fractions import Fraction as F
from itertools import product
from time import process_time
import json
start=process_time()
r=F(79,80); R=F(60); q=F(1,600)
def swap(x):
    y=1/(1/x+q)
    assert 30<=y<x<F('115.005')
    assert r*(x-y)==r*x*x*q/(1+x*q)
    return r*(x-y),y
s,y=swap(R); s2,y2=swap(y)
def matrix(p,priority):
    ev=lambda fn:p*fn(F(15))+(1-p)*fn(F(-10))
    solo_wait=ev(lambda d:swap(y+d)[0])
    w1=ev(lambda d:swap(R+d)[0]); w2=ev(lambda d:swap(swap(R+d)[1])[0])
    both=((s+s2)/2,)*2 if priority=='fair' else (s,s2)
    ww=((w1+w2)/2,)*2 if priority=='fair' else (w1,w2)
    return {(0,0):both,(0,1):(s,solo_wait),(1,0):(solo_wait,s),(1,1):ww}
def diff(m,i,opp):
    a=tuple(1 if j==i else opp for j in (0,1)); b=tuple(0 if j==i else opp for j in (0,1))
    return m[a][i]-m[b][i]
def ne(m):
    return [a for a in m if all(m[a][i]>=m[tuple(1-v if j==i else v for j,v in enumerate(a))][i] for i in (0,1))]
def mixed(m):
    d=[(diff(m,i,0),diff(m,i,1)) for i in (0,1)]
    if any(a*b>=0 for a,b in d):return None
    probs=tuple(-a/(b-a) for a,b in reversed(d))
    for i,(a,b) in enumerate(d):
        assert a*(1-probs[1-i])+b*probs[1-i]==0
    return probs
out={}
for typ in ('fair','priority'):
    m0,m1=matrix(F(0),typ),matrix(F(1),typ)
    roots=[]
    for i,opp in product((0,1),repeat=2):
        lo=diff(m0,i,opp);hi=diff(m1,i,opp)
        roots.append(dict(player=i,opp=opp,root=float(-lo/(hi-lo)),exact=str(-lo/(hi-lo))))
    groups={}
    for j in range(101):
        p=F(j,100);m=matrix(p,typ);eq=str(ne(m));groups.setdefault(eq,[]).append(j)
        for i,opp in product((0,1),repeat=2):
            assert diff(m,i,opp)==(1-p)*diff(m0,i,opp)+p*diff(m1,i,opp)
        mixed(m)
    p=F(47,100) if typ=='fair' else F(1,2)
    m=matrix(p,typ);mix=mixed(m)
    assert mix is not None
    out[typ]=dict(roots=roots,grid={k:[min(v),max(v)] for k,v in groups.items()},example_p=float(p),matrix={str(k):list(map(float,v)) for k,v in m.items()},mixed_wait=list(map(float,mix)))
assert ne(matrix(F(47,100),'fair'))==[(0,1),(1,0)]
assert ne(matrix(F(1,2),'priority'))==[]
print(json.dumps(out,indent=2))
print('CPU',process_time()-start)
