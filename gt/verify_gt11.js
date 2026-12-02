// GT-11: exact moment identities, scaled probabilities.
let n=0;
const pairs=[[0,2],[1,3],[2,4],[0,4]];
for(const p of [1,2,3])for(const a of pairs)for(const b of pairs)for(const c of pairs){
 const ps=[a,b,c],mass=Array(8).fill(0);
 for(let x=0;x<8;x++)for(let z=0;z<2;z++){
  let m=z?p:4-p;for(let j=0;j<3;j++){const q=ps[j][z];m*=x&(1<<j)?q:4-q;}mass[x]+=m;
 }
 const M=mask=>mass.reduce((s,v,x)=>s+((x&mask)===mask?v:0),0);
 if(M(0)!==256)throw Error("mass");
 const m=[M(1),M(2),M(4)].map(BigInt),den=256n;
 const C=(i,j)=>BigInt(M((1<<i)|(1<<j)))*den-m[i]*m[j];
 const c12=C(0,1),c13=C(0,2),c23=C(1,2);
 const T=BigInt(M(7))*den*den-den*(m[0]*BigInt(M(6))+m[1]*BigInt(M(5))+m[2]*BigInt(M(3)))+2n*m[0]*m[1]*m[2];
 const P=BigInt(p),D=ps.map(x=>BigInt(x[1]-x[0]));
 if(c12!==256n*P*(4n-P)*D[0]*D[1])throw Error("cov");
 if(T!==4096n*P*(4n-P)*(4n-2n*P)*D[0]*D[1]*D[2])throw Error("third moment");
 const K=c12*c13*c23;
 if(T*T*P*(4n-P)!==K*(4n-2n*P)**2n)throw Error("prevalence");
 if(c12*c13*256n!==c23*den*den*P*(4n-P)*D[0]*D[0])throw Error("emission");
 if((T>0n)!==(p<2)||(T<0n)!==(p>2))throw Error("orientation");
 n++;
}
// Dependence counterexample: all three views equal a shared bit.
// A: p=1/2, a=b=3/4. B: p=1/4, a=1,b=2/3.
const a=[3,1,1,3]; // latent-state/observation joint masses /8, order 11,10,01,00
const b=[3,0,3,6]; // /12
if(2*(a[0]+a[2])!==8||2*(b[0]+b[2])!==12)throw Error("same observed bit");
if(a[0]*b.reduce((s,v)=>s+v,0)===b[0]*a.reduce((s,v)=>s+v,0)&&a[1]===b[1])throw Error("distinct");
console.log(JSON.stringify({n,dependentCounterexample:true}));
