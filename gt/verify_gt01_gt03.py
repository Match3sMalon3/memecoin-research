from fractions import Fraction as F
from itertools import product
from math import sqrt, isclose
from time import process_time
import json
start=process_time()
q=F(4,5)
policies=list(product((0,1),repeat=2))
# Exact rational enumeration: joint mass of states and both signals, normalized by own signal.
gt1=[]
for pol in policies:
    vals=[]
    for s in (0,1):
        num=den=F(0)
        for g,o in product((0,1),repeat=2):
            mass=F(1,2)*(q if s==g else 1-q)*(q if o==g else 1-q)
            pay=({0:F(-1,10),1:F(1,2)} if g else {0:F(-3,5),1:F(-1,5)})[pol[o]]
            num+=mass*pay; den+=mass
        vals.append(num/den)
    gt1.append((pol, vals,all((v>=0 if p else v<=0) for p,v in zip(pol,vals))))
assert [v for _,v,_ in gt1]==[[F(-1,2),F(-1,5)],[F(-17,50),F(1,5)],[F(-11,50),F(-1,25)],[F(-3,50),F(9,25)]]
assert [eq for _,_,eq in gt1]==[True,True,False,False]
# Independent exhaustive state/signal payoff enumeration; V2/V3 optimize over all 16 policies.
pi,a,b,qf=F(1,20),F(5),F(4,5),F(4,5)
uf=pi*qf*a-(1-pi)*(1-qf)*b
assert uf==F(6,125)
def enumerate_game(qs,delta,variant,eps=F(0)):
    values=[]
    for p in product((0,1),repeat=4) if variant!=1 else [(0,0,1,1)]:
        evf=evs=F(0)
        for g,fs,ss in product((0,1),repeat=3):
            mass=(pi if g else 1-pi)*(qf if fs==g else 1-qf)*(qs if ss==g else 1-qs)
            evf+=mass*fs*(a if g else -b)
            evs+=mass*p[2*ss+fs]*(a-delta*fs if g else -b-eps*fs)
        values.append((evs,p))
    return evf,max(values)
for qs in map(F,['.85','.90','.95','.99','1']):
    dstar=(qs-qf)*(a+(1-pi)/pi*b)/(qs*qf)
    assert enumerate_game(qs,dstar,1)[1][0]==uf
    assert enumerate_game(qs,dstar+F(1,100),1)[1][0]<uf
    assert enumerate_game(qs,dstar-F(1,100),1)[1][0]>uf
assert enumerate_game(q,F(0),2)[1][0]==F(81,625)
assert enumerate_game(q,F('2.55'),2)[1][0]==uf
assert enumerate_game(F(1),F('6.5'),1)[1][0]==F(-1,100)
assert enumerate_game(F('.99'),a,3,F('.16'))[1][0]==F('.04342')
assert enumerate_game(F('.995'),a,3,F('.16'))[1][0]==F('.04671')
assert enumerate_game(F('.999'),a,3,F('.16'))[1][0]==F('.049342')
# For q_p>1/2 the contrarian high-private-signal cell is sole positive cell when delta>=a (parameters here).
qp_profit=F(608,658); qp_beat=(uf+F('.608'))/F('.658')
assert enumerate_game(qp_beat,a,3,F('.16'))[1][0]==uf
# GT03 primary mapping, both states affected, exact algebra at chosen X.
r=F(79,80); x=F(30)
rows=[]
for qs in map(F,['.85','.90','.95','.99','1']):
    base=pi*qs*a-(1-pi)*(1-qs)*b
    A=pi*qs*(1+a)*qf+(1-pi)*(1-qs)*(1-b)*(1-qf)
    def root(t):
        return 0. if t<=0 else None if t>=A else float(x)*(1/sqrt(float(1-t/A))-1)
    for X in (F(0),F(1),F(10),F(30),F(80)):
        m=(1+X/x)**2
        direct=pi*qs*((1-qf)*a+qf*((1+a)/m-1))+(1-pi)*(1-qs)*(-qf*b+(1-qf)*((1-b)/m-1))
        assert direct==base-A*(1-1/m)
    rows.append(dict(qs=float(qs),base=float(base),A=float(A),relative_X=root(base-uf),absolute_X=root(base)))
# Finite stake: exact constant-product swap, distinct second implementation using reserve subtraction.
# Fixed external terminal reserves, own buy is additional reserve, no migration or real-SOL cap breach.
k=F(30)*F(1073000000)
def payout(x,z,s):
    d=r*s; Q=k*d/(x*(x+d)); R=z+d
    return r*R*R*Q/(k+R*Q)
def direct(x,z,s):
    d=r*s; Q=k/x-k/(x+d); R=z+d
    gross=R-k/(k/R+Q)
    assert gross<=R-30 # real reserve floor (classic curve)
    return r*gross
# Feasible illustration, x=45, terminal G=90 and B=30, queue additions 0,5,20.
finite=[]
for X,z in product(map(F,[0,5,20]),map(F,[30,90])):
    xx=F(45)+X
    small=F(1,1000000)
    val=payout(xx,z,F(1,2)); assert val==direct(xx,z,F(1,2))
    assert isclose(float(payout(xx,z,small)/small),float(r*r*(z/xx)**2),rel_tol=1e-6)
    finite.append(dict(X=float(X),z=float(z),finite_roi=float(val/F(1,2)-1),small_roi=float(r*r*(z/xx)**2-1)))
# Zero-external-move round trip: same x=z, returns exactly r^2*s.
assert payout(F(45),F(45),F(1,2))==r*r*F(1,2)
print(json.dumps(dict(gt01=[dict(policy=p,values=list(map(str,v)),equilibrium=e) for p,v,e in gt1],gt02=dict(UF=str(uf),v2_at_zero='81/625',v2_boundary='51/20',v3_profit_threshold=float(qp_profit),v3_beat_threshold=float(qp_beat)),gt03_rows=rows,terminal_G=30*sqrt(6)/float(r),terminal_B=30*sqrt(.2)/float(r),finite=finite,cpu_seconds=process_time()-start),indent=2))
