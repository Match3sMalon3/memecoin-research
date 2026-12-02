// GT-09 exact integer-scaled verification; Node.js or equivalent JS runtime.
const start=Date.now();
const increments=[3,-2,3,-2], initial=40;
const mechanisms=[{name:"fresh",increments:[3,-2,3,-2],future:2},{name:"recycling",increments:[3,-2,3,-2],future:0}];
const observe=m=>({path:m.increments.reduce((a,x)=>[...a,a[a.length-1]+x],[initial]),buyCount:m.increments.filter(x=>x>0).length,sellCount:m.increments.filter(x=>x<0).length,grossBuy:m.increments.filter(x=>x>0).reduce((a,b)=>a+b,0),grossSell:-m.increments.filter(x=>x<0).reduce((a,b)=>a+b,0)});
if(JSON.stringify(observe(mechanisms[0]))!==JSON.stringify(observe(mechanisms[1])))throw Error("observations differ");
let checks=0,identified=0,uninformative=0;
const collisions=new Map();
for(let a=0;a<=4;a++)for(let b=0;b<=4;b++)for(let p=0;p<=4;p++){
 // a=sensitivity*4, b=specificity*4, p=prevalence*4; y=P(test positive)*16.
 const y=a*p+(4-b)*(4-p), det=a+b-4;
 if(y!==4*(4-b)+det*p)throw Error("mixture identity");
 if(det){if((y-4*(4-b))!==det*p)throw Error("inverse");identified++}
 else{if(y!==4*a)throw Error("rank zero");uninformative++}
 if(!collisions.has(y))collisions.set(y,new Set());collisions.get(y).add(p);
 checks++;
}
let minimax=Infinity, arg=[];
for(let w=0;w<=4;w++){const lossG=4-w,lossB=w,m=Math.max(lossG,lossB);if(m<minimax){minimax=m;arg=[w]}else if(m===minimax)arg.push(w)}
if(minimax!==2||arg[0]!==2)throw Error("minimax");
const out={observation:observe(mechanisms[0]),futureCash:mechanisms.map(x=>x.future),checks,identified,uninformative,unknownErrorRateYHalfPrevalences:[...collisions.get(8)].sort().map(x=>x/4),minimaxRegret:minimax/4,randomWaitProbability:arg[0]/4,elapsedMs:Date.now()-start};
console.log(JSON.stringify(out));
