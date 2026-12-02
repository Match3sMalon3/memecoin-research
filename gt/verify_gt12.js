// GT-12 exact rational probabilities, common denominator 1024.
const pairs=[[0,2],[1,3],[2,4],[0,4]], D=1024n;let n=0;
function law(p,ps){return Array.from({length:16},(_,x)=>[0,1].reduce((s,z)=>s+BigInt(z?p:4-p)*ps.reduce((m,v,j)=>m*BigInt(x&(1<<j)?v[z]:4-v[z]),1n),0n))}
function moments(mass){const M=mask=>mass.reduce((s,v,x)=>s+((x&mask)===mask?v:0n),0n);const C=(i,j)=>D*M((1<<i)|(1<<j))-M(1<<i)*M(1<<j);return {M,C}}
for(const p of [1,2,3])for(const a of pairs)for(const b of pairs)for(const c of pairs)for(const d of pairs){
const ps=[a,b,c,d],mass=law(p,ps),{M,C}=moments(mass);
if(M(0)!==D||C(0,1)*C(2,3)!==C(0,2)*C(1,3)||C(0,1)*C(2,3)!==C(0,3)*C(1,2))throw Error("tetrad");
const dd=BigInt(d[1]-d[0]),da=BigInt(a[1]-a[0]),P=BigInt(p);
if(C(0,3)*256n!==D*D*P*(4n-P)*da*dd)throw Error("fourth");
if(M(8)*16n!==D*(4n*BigInt(d[0])+P*dd))throw Error("mean");
n++;
}
const base=law(2,Array(4).fill([1,3]));
const parity=x=>[0,1,2,3].reduce((s,j)=>s+((x>>j)&1),0)%2;
const pert=base.map((v,x)=>v+(parity(x)?-1n:1n));
const m0=moments(base),m1=moments(pert);
if(pert.some(x=>x<0n))throw Error("negative");
for(let m=0;m<15;m++)if(m0.M(m)!==m1.M(m))throw Error("lower moment");
if(m0.M(15)===m1.M(15))throw Error("full moment");
console.log(JSON.stringify({cases:n,base:base.map(String),perturbed:pert.map(String),denominator:1024,allLowerMomentsEqual:true,fullMomentDifference:String(m1.M(15)-m0.M(15))}));