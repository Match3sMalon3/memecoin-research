# GT-07B — exit preemption with private noisy signals (results)

CRP v1.0 + ECP v1.0, 1 Dec 2026. Spec `docs/GT-07B-spec.md`, registered at 93917a2 before calculation.
- **Code:** `gt/gt07b.py` (exact Fractions); `gt/gt07b_summary.py`; cross-check `gt/tests_gt07b.py`, which recomputes every equilibrium payoff and the mixed-strategy deviation conditions by a different computation path (sympy, state-conditional action probabilities): 150/150 agree.
- **Outputs:** `gt/gt07b_results.json`, `gt/gt07b_summary.json`.
- **CPU:** 0.94 s of 60. 2 variants (fair, priority). 150 games: 3 priors × 25 signal pairs × 2 variants.

This is a stylised abstract game with synthetic payoffs. **Payoffs are liquidation proceeds of positions already held.** Nothing here is a statement about positive net trading profit, and nothing is an execution system.

## Method notes

- All 16 pure profiles were checked exactly. Mixed equilibria were found by equal-size support enumeration with exact linear algebra and a no-profitable-deviation check.
- **Degenerate games (q_i = 1/2):** SW and WS are exactly payoff-equivalent to the 50/50 mixture of SS and WW (asserted). For that player the strategy set was reduced to {SS, WW}.
- **Limitation:** equal-size support enumeration is complete only for nondegenerate games. Nondegeneracy of the q_i > 1/2 games was not separately proved, so additional equilibria with unequal supports cannot be excluded formally.
- **One equilibrium was found in each of the 150 games.**

## Results

**R1. Informative symmetric signals give a cutoff equilibrium.** For q ∈ {3/5, …, 9/10} at every prior, in both variants, the unique equilibrium is (SW, SW): sell on a low signal, wait on a high one.

**R2. Private information can escape the preemption dilemma.**
- In the common-belief game (q = 1/2) at p0 = 2/5 and 9/20, the equilibrium is (sell, sell) with 4.9375 each. This is the GT-07A dilemma region (4/11, 0.4635).
- With q = 3/5 both players get 5.2029 (p0 = 2/5) or 5.3077 (p0 = 9/20), rising to 5.7459 or 5.8650 at q = 9/10.

**R3. …but weak information can also lower both payoffs (counterexample).**
- At p0 = 1/2 the common-belief equilibrium is (wait, wait), with 5.4665 each.
- With q = 3/5 signals the equilibrium becomes (SW, SW), with **5.4126 each, lower for both**. A low signal triggers preemption that common uncertainty had held back.
- Private information is not necessarily welfare-improving in this game.

**R4. Better information does not guarantee a higher payoff (counterexample).**
- Fair variant, q0 = 3/5 against an uninformed rival (q1 = 1/2). The rival's equilibrium strategy is always to sell (SS), so it pre-empts.
  - p0 = 2/5: informed **5.0091** against uninformed **5.1530**.
  - p0 = 9/20: informed 5.1130 against uninformed 5.1574.
- From q0 = 7/10 upward, the informed player earns more.

**R5. A rival's information affects your payoff non-monotonically.**
- At p0 ∈ {2/5, 9/20}, player 0 is better off against an informed rival than an uninformed one. An uninformed rival always sells; an informed one waits on high signals.
  - Example: p0 = 2/5, q0 = 3/5: 5.0091 against q1 = 1/2, but 5.2029 against q1 = 3/5.
- Beyond that point, each increase in the rival's precision lowers player 0's payoff slightly (5.2029 → 5.1606 as q1 goes 3/5 → 9/10).
- At p0 = 1/2 the uninformed rival waits (WW), and any rival information lowers your payoff.

**R6. The value of priority, holder's payoff in V2 minus V1 at equal signals:**

| p0 | q = 1/2 | 3/5 | 7/10 | 4/5 | 9/10 |
|---|---|---|---|---|---|
| 2/5 | +0.4489 | +0.2702 | +0.3241 | +0.3967 | +0.4882 |
| 9/20 | +0.4489 | +0.2784 | +0.3340 | +0.4090 | +0.5034 |
| 1/2 | **−0.0802** | +0.2865 | +0.3440 | +0.4214 | +0.5187 |

- That is about 5–10% of a position worth about 5.4.
- **Counterexample: priority can be worth less than nothing.** At p0 = 1/2 with no information, priority destroys the mutual-waiting equilibrium. The holder gets 5.3864 in the unique mixed equilibrium of V2, against 5.4665 under fair priority.

**R7. Better signal versus better priority.** The two are of the same order and neither dominates. Example: p0 = 9/20, rival q1 = 7/10.
- Raising one's own q from 7/10 to 9/10 (fair) adds +0.394.
- Priority at q = 7/10 adds +0.334.
- Signal value grows with precision gaps. Priority value also grows with common precision (R6).

**R8. Competition cost (benchmark).**
- A lone holder with the same signal and optimal cutoff (wait iff posterior > 138/385) gets, for example, 6.2351 at p0 = 9/20, q = 4/5. That is against 5.6804 per player in the symmetric equilibrium.
- The gap mixes strategic loss with the mechanical effect of a second position on the same curve. It is not a pure "price of competition".

## Unresolved

- **U-7B-1:** completeness of mixed-equilibrium enumeration for nondegenerate games was not proved (see Method notes).
- **U-7B-2:** two signals and two actions only. Continuous signals, more holders and repeated periods are not modelled.
- **U-7B-3:** GT-06 CE-D (floor holding cost) is still **not executed**. It would have been a third variant; it needs its own registration.

## C01–C12 (brief)

- C01: advances the exit branch (information against priority in a strategic exit). C02: Bayesian games.
- C03: R4 and R6 contradict the intuitions that better information and priority always help.
- C04/C05: scoped to the registered grid. C06: no data. C07: 0.94 s of 60, 2 variants.
- C08: exact enumeration plus an independent recomputation. C10: no infrastructure. C11: holdout untouched.
- C12: limitations stated; no profit claim.
