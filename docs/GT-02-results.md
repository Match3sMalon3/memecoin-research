# GT-02 — Strategic inference versus execution speed (results)

Protocol: CRP v1.0 (`docs/CRP-v1.0.md`, commit 1483ee4). Code: `gt/gt02.py`, `gt/run_gt02.py`. Output: `gt/gt02_results.json`. CPU used: **0.63 s** of the 60 s budget.

## 0. Checkpoint

- **Master conjecture branch:** M-GT (game theory). Can transferable expertise, meaning better inference about state and about other players, beat a structural speed disadvantage?
- **Proposition:** under what conditions does a slower participant with better state inference earn more than a faster participant with worse inference? Where is the boundary, and where can inference *not* compensate?
- **Budget declared:** 3 model variants, existing libraries only (numpy, sympy), no data, 60 CPU s. **Used: 0.63 s.** Budget sufficient.
- **Verification class (C08):**
  - Mathematical derivation, with the V1 boundary checked symbolically by sympy.
  - Synthetic Monte Carlo agreement: 400k draws per point, 18 points, max |z| = 1.23.
  - **No empirical evidence and no executable economic performance.**
  - Parameter values below are **illustrative, not calibrated**.

## 1. GT-01 reconstruction: not possible this cycle

ChatGPT's GT-01 (Bayesian coordination game: priors, signal dependence, payoffs, equilibrium claims) is **not in the repository** (searched up to commit 1483ee4 and the remote) and not in the Project docs. The only coordination-game material present is Claude's SG-cycle1 logit focal-point sketch.

I have not reconstructed a document I cannot see. Instead, GT-02 builds its own Bayesian entry game below from stated assumptions, so that GT-01 can be checked against it once it is committed. **Unresolved dependency U1:** commit GT-01 to `docs/`.

## 2. Common model

**State and payoffs:**
- State θ ∈ {G, B}, prior P(G) = π.
- In G an entrant gains **a** if first in the execution queue and **a − δ** if second. δ is the speed premium: the price already pushed up by the faster entrant.
- In B an entrant loses **b**.

**Signals:** binary and symmetric with precision q, i.e. P(h | G) = P(l | B) = q.

**Players:**
- F (fast) executes first whenever both enter.
- F's payoff does not depend on S (assumption A5: ignores the positive externality of S's later buy on F's exit).
- So F has a dominant strategy and every equilibrium is "F's single-agent optimum + S's best response" (dominance-solvable; unique in pure strategies when the cell inequalities are strict).

**F's optimal strategy:**
- F enters iff its posterior satisfies P(G|s)·a > P(B|s)·b.
- The informative strategy (enter on h only) is optimal iff P(G|h)·a > P(B|h)·b ≥ P(G|l)·a.
- In the trench-like illustration (π = 0.05, a = 5, b = 0.8), it is optimal for q ≥ 0.8 but **not for q = 0.7**: with a 5% prior, a 70%-accurate signal is not worth acting on.

**Illustrative parameter sets:**
- *trench-like:* π = 0.05, a = 5, b = 0.8.
- *balanced:* π = 0.3, a = 1, b = 0.5.

## 3. Variant V1: simultaneous moves, independent signals, entry penalty only

**Payoffs.** Both use informative strategies, with signals conditionally independent given θ:

U_F = π q_F a − (1−π)(1−q_F) b
U_S = π q_S (a − δ q_F) − (1−π)(1−q_S) b

(S pays δ only in G states where F also entered, probability q_F.)

**Theorem 1 (boundary).** For q_S > q_F, U_S > U_F iff δ < δ*, where

δ* = [(q_S − q_F) / (q_S q_F)] · [a + ((1−π)/π) · b]

∂(U_S − U_F)/∂δ = −π q_F q_S < 0, so the boundary is unique. sympy confirms the closed form.

**Reading:**
1. Better inference pays twice: through gains in G (the a term) and **through avoided losses in B, scaled by the prior odds of failure (1−π)/π**.
2. Speed pays only in G.
3. Therefore **the rarer good coins are (small π), the more inference is worth relative to speed.** In the trenches π is small.
4. This runs against the intuition that speed dominates everything.

**Absolute profitability** (a separate question from beating F): U_S > 0 iff δ < [a − (1−π)(1−q_S) b / (π q_S)] / q_F.

**Illustration (trench-like, q_F = 0.8):** δ*/a = 0.30 at q_S = 0.85, 0.56 at 0.90, 0.80 at 0.95, and 0.97 at 0.99.

## 4. Variant V2: S observes F's entry (delay buys information)

**Setup.**
- S acts after seeing whether F entered. If F plays informatively, F's action reveals F's signal.
- S best-responds in each of the four cells (s, F action). The value of a cell is:
  V(s, f) = π P(s|G) P(f|G) (a − δ·1[f = in]) − (1−π) P(s|B) P(f|B) b
- U_S = Σ max(0, V).
- **Closed-form cell rule:** S enters at (h, in) iff δ < a − (1−π)(1−q_S)(1−q_F) b / (π q_S q_F), and analogously for the other cells.

**Result 2 (being slow can be an advantage).**
- With **equal** inference (q_S = q_F = 0.8, trench-like), S's best response is "enter only when my signal is h **and** F entered". S uses F as a second opinion.
- U_S = 0.130 against U_F = 0.048 at δ = 0. S still wins at δ = 0.3a: U_S = 0.082 (exact boundary δ = 2.55 = 0.51a).
- In low-prior games, a confirmation strategy beats acting alone.
- Balanced setting: the advantage is small and disappears by δ = 0.1.

**Caveat that limits V2.** It requires F's entry to carry information. Snipers and launch-block bundlers that buy nearly everything make F's action uninformative. That is the V3 regime.

## 5. Variant V3: shared public information, private edge, exit race

**Setup.**
- F sees only a common public signal c (precision q_c) and enters iff c = h. F's entry reveals nothing S lacks.
- S sees c plus a private signal p (precision q_p), conditionally independent given θ. That private signal is the "superior understanding": culture, other players, narrative.
- When both hold in B, S loses b + ε, because F exits first (the exit race).
- Cell values:
  - V(c, p) = π P(c|G) P(p|G) (a − δ·1[c=h]) − (1−π) P(c|B) P(p|B) (b + ε·1[c=h])

**Results (trench-like, q_c = 0.8, ε = 0.2b):** the boundary δ*/a is 0.56 at q_p = 0.85, 0.63 at 0.90, 0.79 at 0.95, and 0.97 at 0.99.

## 6. Counterexamples: where inference cannot compensate

**CE1 (V1, perfect inference loses).**
- With q_S = 1: U_S = π (a − δ q_F) < 0 iff δ > a / q_F.
- When fast entrants push the price past the good-state value (δ q_F > a), even a perfect forecaster loses money on every good coin and gains nothing on bad ones.
- Example: δ = 1.3a, q_F = 0.8 gives U_S = −0.01.
- Bonding curves make this real. Price ∝ R1², so a slow buyer behind X SOL of fast buying pays ((30 + X)/30)² times the early price.

**CE2 (V3 with δ ≥ a, the contrarian trap).**
- Every cell with c = h is worthless to S, so S can earn only by buying coins the public signal **rejected**.
- That requires LR_p > [(1−π)/π] · LR_c · (b/a), where LR = q/(1−q). Trench-like values give LR_p > 12.2, i.e. q_p > 0.924, just to earn anything.
- S beats F only when q_p > ≈0.995:
  - U_S = 0 at q_p = 0.90.
  - U_S = 0.043 at 0.99 and 0.047 at 0.995, both below U_F = 0.048.
  - U_S = 0.049 at 0.999.
- **When speed premia are large, better inference must be near-perfect, and it must be contrarian.**

## 7. New knowledge (summary)

1. The inference-versus-speed boundary has the closed form above (Theorem 1). Inference value carries a (1−π)/π loss-avoidance term that speed lacks, so **low base rates favour inference.**
2. Delay is not purely a cost. When fast players' actions are informative, a slow player can profit from confirmation (V2). That advantage disappears when fast players act indiscriminately (V3).
3. There are hard failure regions:
   - δ q_F > a, where even perfect inference loses;
   - δ ≥ a with only public information shared, where only near-perfect contrarian private signals pay.
4. **What decides the trenches is therefore empirical:**
   - δ, the price premium a slow entrant pays (a function of fast-entrant SOL on the curve);
   - whether fast entrants' actions carry information;
   - π, a and b, measured at the horizon where a human acts.
   
   None of these is assumed known here.

## 8. Unresolved propositions

- **U1:** GT-01 not in the repository (dependency).
- **GT-03 (next proposition):** map δ to bonding-curve mechanics, δ(X) = a-scale loss from entering behind X SOL of fast buying, with price factor ((30+X)/30)². Locate where observed early-buying volumes put the trenches relative to the δ*-boundary and to the CE1 region (δ q_F > a). This is analytic plus the existing aggregate columns (`f10_rs`, `f10_bundle_wallets`, `f10_n_buys`) on development data. It needs no wallet acquisition and no holdout.
- **GT-04:** endogenise F's informativeness (sniper populations mixing indiscriminate and informed fast players) to find when V2's confirmation advantage survives.
- **EGT cycle 1 P2** (counterparty identity, spec committed 95a2ae0): registered, **not run** this cycle by the user's direction to focus on GT-02. It stays pre-registered and unchanged.

## 9. Drift audit (CRP §4, C01–C12)

| Control | Status |
|---|---|
| C01 objective lock | Advances M-GT: whether inference expertise can offset structural speed disadvantage. |
| C02 diversity | Game theory and Bayesian decision theory; no transaction statistics. |
| C03 independent reasoning | ChatGPT's GT-01 could not be independently verified: missing (U1). |
| C04 scoped falsification | Counterexamples reject only "inference always compensates", within these models. |
| C05 alternative formulation | Three materially different information structures (V1–V3). |
| C06 data independence | Analysis needed no data. |
| C07 budget | Declared 60 s, used 0.63 s, stopped at scope. |
| C08 verification | Symbolic + Monte Carlo agreement; illustrative parameters only. |
| C09 continuity | Next action: GT-03. |
| C10 no artificial progress | No dashboards or infrastructure. |
| C11 context integrity | Holdout untouched; constraints unchanged. |
| C12 honesty | No calibration claimed; GT-01 not fabricated. |

**§4 circuit breaker:** this is not a variation of an earlier mechanism. It is the first analytic treatment of speed versus inference.

**Deviation:** Claude both derived and verified this model. Per §8 a second pass by the same model is not independent verification; adversarial review by ChatGPT is requested.
