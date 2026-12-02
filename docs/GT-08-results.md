# GT-08 results — carrying cost and settlement risk
Registered 2d23c98523c7a27403814550f7b3c4667be496ff. The risk-neutral incremental value of waiting is D=hZ+(1-h)B-c-L. Strict waiting iff D>0; strict immediate liquidation iff D<0; equality gives indifference. V1: h=1, so waiting iff Z-L>c; zero cost and Z>=L guarantee weak, not strict, preference. V2: D=h(Z-B)-(L-B+c). If Z>B, waiting iff h>(L-B+c)/(Z-B). If Z=B, D=B-L-c<=0 under B<=L. If Z<B (outside registered Z>=L>=B domain), use original inequality, not the threshold. With h=0, waiting cannot strictly dominate when B<=L and c>=0. With L=B=0, waiting iff hZ>c. A quoted virtual floor is not an executable cash floor. Counterexample L=1,Z=2,h=1/2,B=0,c=1/2: D=-1/2 despite Z>=L. Another L=1,Z=1,h=1,c=1/2: D=-1/2 despite guaranteed settlement.
Exact scaled integer enumeration executed in JS: 162 cases (including duplicate B=0 when L=0), 43 strict wait, 80 strict sell, 39 ties; both expressions agree in all cases. Reproduction code:
```js
let n=0,wait=0,sell=0,tie=0;
for(const L of [0,1,2])for(const Z of [L,L+1,L+2])for(const h of [0,1,2])for(const B of [0,L])for(const c of [0,1,2]){
const diff=h*Z+(2-h)*B-c-2*L;
if(diff!==h*(Z-B)-(2*(L-B)+c))throw Error("identity");
n++;if(diff>0)wait++;else if(diff<0)sell++;else tie++;
}
console.log({n,wait,sell,tie});
```
Here h and c in code are twice their actual values. V1 subset h=2. CPU not separately instrumented; tiny fixed enumeration, no paid resources. Verdict: unconditional floor-holding proposition rejected within abstract scope; costless guaranteed nondecreasing executable proceeds proposition supported weakly. No empirical or trading claim, no new data. C01 exit, C02 stopping theory, C03 original derivation and arithmetic check (not fresh-agent review), C04 scoped, C05 settlement/carrying-cost extension, C06 no data, C07 bounded grid, C08 theorem/synthetic only, C09 next observation identifiability, C10 no infrastructure, C11 holdout and history unchanged, C12 runtime and independent review limitations disclosed.