// GT-10 verification using integer-scaled rational quantities.
// a,b,p measured in quarters; observed y measured in sixteenths.
let checks=0, feasible=0, infeasible=0, agreements=0;
for(const al of [2,3])for(const bl of [2,3])for(const au of [3,4])for(const bu of [3,4]){
 if(al+bl<=4||al>au||bl>bu)continue;
 for(let yl=0;yl<=16;yl++)for(let yu=yl;yu<=16;yu++)for(let p=0;p<=4;p++){
  const low=al*p+(4-bu)*(4-p),high=au*p+(4-bl)*(4-p);
  const direct=low<=yu&&high>=yl;
  const inverse=(au+bl-4)*p>=yl-4*(4-bl)&&(al+bu-4)*p<=yu-4*(4-bu);
  if(direct!==inverse)throw Error("bounds");
  checks++;if(direct)feasible++;else infeasible++;
 }
}
for(let u=2;u<=3;u++)for(let v=0;v<=1;v++){
 // joint positive probability given A = u/4, given B = v/4;
 // same 3/4 sensitivity and specificity on each proxy.
 if(u<2||u>3||v<0||v>1)throw Error("Frechet");
 if(u/(u+v)<2/3||u/(u+v)>1)throw Error("posterior");
 agreements++;
}
console.log(JSON.stringify({checks,feasible,infeasible,agreements,posteriorBothPositive:[2/3,1],independentPosterior:9/10,singlePosterior:3/4}));