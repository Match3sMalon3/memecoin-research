# GT-04 — Heterogeneous fast-player informativeness: results
1 Dec 2026. CRP v1.0 + ECP v1.0. Preregistered 59678af9bbac564b0360b3c7451d386d190bfe13. Executed the committed Python Fraction verifier locally: 2,142 grid cases plus targeted assertions, 3.254534 CPU seconds. All passed. Local git hash-object = c7f23895d91d107b7e6e9d34fe428a8ba3e4f07d, matching GitHub blob at b82820ce4a7f213aeacfbcb2b5873b9114e279ec. This is original theory and exhaustive computational verification, not fresh-agent review or empirical performance.

## Proposition and proof
GT-02 V2 parameters pi=.05, a=5, b=.8, q=.8. Hidden fast type is informed with probability t independently of state, otherwise enters with probability u independently of state. Thus g=P(F enters|G)=u+(.8-u)t and h=P(F enters|B)=u+(.2-u)t. Informed fast enters on high. Fast random type is exogenous, not an equilibrium. Slow sees its own conditionally independent signal and fast action. Compare with a blind slow player with its own signal and identical cost structure. Delta>=0 paid only in G when fast entered (GT-02 additive game, NOT GT-03 physical curve).
For own signal s and fast action f, let
J_sf=pi P(s|G)P(f|G)(a-delta*f)-(1-pi)P(s|B)P(f|B)b.
V_obs=sum_sf max(0,J_sf); V_blind=sum_s max(0,J_s0+J_s1).
The positive-part inequality proves V_obs>=V_blind. For each s, the difference is min(abs(J_s0),abs(J_s1)) if signs are opposite, else zero. Strict observation value arises iff at least one own-signal cell has opposite strictly preferred actions depending on observed f. This can be information about execution cost rather than about hidden market state. Observation is assumed free and available before decision; no extra waiting cost is modelled.
The low-signal cells are nonpositive for the registered parameters (in-entry likelihood ratio g/h<=4 when defined; out-entry ratio <=1). High-signal cells H_in and H_out determine the optimum.

## Variant 1: u=1, indiscriminate buyers always enter
H_in=.048-.04 delta+(.0816+.008 delta)t; H_out=-.0816 t.
V_obs=max(0,H_in); V_blind=max(0,H_in+H_out). Positive iff H_in>0.
At delta=2, t>20/61; at delta=3, t>15/22. At t=0 fast action is constant and observation has zero value. At t=1 both variants reproduce GT-02 V2 .1296 at delta=0 and tie F at delta=2.55.

## Variant 2: u=.5, random type enters half the time
H_in=.024-.02 delta+(.1056-.012 delta)t; H_out=.024-.1056t.
V_obs=max(0,H_in)+max(0,H_out); V_blind=max(0,H_in+H_out).
H_out>0 iff t<5/22. For 0<=delta<=5, H_in>0 iff t>(.02 delta-.024)/(.1056-.012 delta).
For delta>2.112 and <=5, the two positivity intervals are disjoint: there is a no-trade interval [5/22,(.02 delta-.024)/(.1056-.012 delta)] intersected with [0,1]. At delta=2.112 the boundaries touch. At delta=3 this interval is [5/22,15/29]. For delta>=5, following fast entry never strictly pays; only high-signal F-out can pay.
Counterexample: at t=0,u=.5,delta=3, g=h=.5, so fast action reveals no information about G vs B, yet V_obs=.024, V_blind=0. Observing absence of a fast entry reveals no penalty applies. At t=1/3 neither action pays. At t=.75 confirmation (high,F-in) pays .0162. More informed opponents can first eliminate then restore a different opportunity.

Exact computed examples at delta=3,u=.5:
t | V_obs | V_blind | UF | optimal slow policy
0 | .024 | 0 | -.255 | high,F-out
.25 | 0 | 0 | -.17925 | abstain
.5 | 0 | 0 | -.1035 | abstain
.75 | .0162 | 0 | -.02775 | high,F-in
1 | .0336 | 0 | .048 | high,F-in

Relative vs absolute: UF=-.51+.558t for u=1, or -.255+.303t for u=.5; positive iff t>85/93 or t>85/101, respectively. When UF>0, H_out<0. Strict slow superiority iff delta<(.558-.4764t)/(.04-.008t) or delta<(.279-.1974t)/(.02+.012t), respectively. When UF<0 even abstaining beats F, so relative superiority is not an economic edge. Funding of the exogenously losing population is unmodelled.

## Data access
Read-only HF listing: private Subtl3/memecoin-research-data contains only .gitattributes; public loopholetape/pumpfun-launches/data/launches contains pre-cutoff parquet files. Local curl HEAD to pinned revision afb233f3 and 2026-09-27 file failed DNS (curl 6); local pyarrow and duckdb absent. No raw rows read, no paid compute, no holdout. GT-03 empirical calibration remains unresolved in this access path.

## Checkpoint
Verdicts: supported within scope (mathematical) for observation value decomposition and nonmonotonicity; disproved within scope for the blanket inference that state-uninformative action has no decision value. No trading claim. C01 M-GT; C02 Bayesian strategic inference; C03 original derivation and independent policy enumeration; C04 scoped; C05 heterogeneous types; C06 theory continued despite data barrier; C07 3.255 CPU seconds of 60, two variants; C08 theorem and synthetic checks only, fresh-agent referee pending; C09 commit and ledger then next cycle; C10 no infrastructure; C11 original GT-02/03 and holdout preserved; C12 exogenous type, additive payoff and free observation limitations disclosed. Next: examine whether the nonmonotonic result survives physically admissible GT-03 curve payoffs, or whether action-conditioned value is different. Register separate bounded GT-05; empirical data access alternatives remain open.
