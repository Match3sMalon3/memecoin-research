# GT-07B — exit preemption with private noisy signals (registration)

CRP v1.0 + ECP v1.0. Registered by Claude on 1 Dec 2026, before any calculation (Issue #2, item 3). This is a stylised Bayesian decision game with synthetic payoffs: an abstract model, not a deployment or execution system. No data, no holdout, no trading claim.

## Model

- **Curve and timing** as in GT-07A:
  - Reserve R0 = 60, two equal pre-held positions with RQ/k = x/600, r = 79/80.
  - Sale proceeds P(x) = r x²/(600 + x); reserve after a sale y(x) = 600x/(600 + x).
  - One period of external flow: +15 in C, −10 in E. Forced sale next period.
- **Hidden state** θ ∈ {C, E}, prior P(C) = p0.
- **Private signals.** Player i observes s_i ∈ {l, h} with P(h | C) = P(l | E) = q_i. Signals are conditionally independent given θ.
- **Actions** a_i ∈ {sell now, wait}, chosen simultaneously.
- **Pure Bayesian strategies:** σ: {l, h} → {sell, wait}, giving 4 per player:
  - SS: always sell;
  - SW: sell on l, wait on h;
  - WS: wait on l, sell on h;
  - WW: always wait.
- Ex-ante payoffs come from the exact 4×4 normal form, averaging over (θ, s_0, s_1) with the GT-07A payoff entries given θ.
- **Variants (2):**
  - V1: fair-coin priority when both sell, or both sell next period.
  - V2: deterministic priority to player 0.
- **Registered grid (no tuning):**
  - p0 ∈ {2/5, 9/20, 1/2}, chosen to fall inside GT-07A's dilemma, anti-coordination and mixed regions.
  - q_0, q_1 ∈ {1/2, 3/5, 7/10, 4/5, 9/10}.

## Analyses

1. **All pure Bayesian Nash equilibria:** enumerate all 16 profiles and check best responses exactly.
2. **Mixed equilibria where tractable:** support enumeration over equal-size supports with exact rational linear algebra, checking that no unused strategy is a profitable deviation.
   - Games with q_i = 1/2 have payoff-duplicate strategies. They are flagged **degenerate**: pure equilibria are reported, and mixed sets may be continua.
3. **Benchmarks:**
   - **Common-belief game:** no private signals, which is GT-07A at p0.
   - **Unilateral stopping:** a lone holder with signal q_i waits iff the posterior P(C | s_i) > 138/385.
4. **Value of a better signal versus better priority:**
   - Better signal: player 0's equilibrium payoff as q_0 rises with q_1 fixed (V1).
   - Better priority: player 0's payoff in V2 minus V1 at equal signals.
   - With multiple equilibria, min and max over equilibria are reported, making equilibrium selection explicit.
5. **Separation of claims:**
   - Payoffs are liquidation proceeds of positions already held, so no entry cost is included.
   - Information advantage and equilibrium selection affect the *split* of proceeds. **No statement about positive net trading profit is made or implied.**

## Budget and stopping

- 60 CPU s, 2 variants, exact Fractions.
- The proposed floor holding-cost proposition (GT-06 CE-D) is **not** included. It would be a third variant and needs its own registration.
- Stop after verified results, Ledger and preservation.
