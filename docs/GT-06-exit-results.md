# GT-06 — Exit timing as finite-horizon optimal stopping (results)

CRP v1.0 + ECP v1.0, 1 Dec 2026. Spec `docs/GT-06-exit-spec.md`, registered at 577ca28 before calculation. Code `gt/gt06_exit.py`: exact Fractions, backward induction over all 2^6 histories. Output `gt/gt06_results.json`. CPU **0.036 s** of 60. Parameters are illustrative, not calibrated. No holdout.

## 1. Source

Spyzer ch. 9 pp. 76–77 was read from Don's uploaded PDF. Paraphrase:
- Write the thesis and the sell condition before buying.
- Hold while the thesis is intact; act when it is not.
- Re-underwrite: would you buy now, and how much? The difference from your holding is what to sell.

These are the author's claims, not verified profitability.

## 2. Analytic results (proved; asserted numerically)

- **P1 (marked overstates executable value).** The gross sale of Q tokens at reserve R is R²Q/(k + RQ) < R²Q/k = M(R). So L(R) < r·M(R) for every Q > 0. A profit target defined on marked value is never reached in executable terms when the marked multiple is in [m, m/r).
- **P2 (buy-cost wedge).** The cash to buy Q tokens now is c(R) = [k/(k/R − Q) − R]/r, and c(R) > L(R) for all Q > 0: fees on both sides plus convex slippage. Asserted on the whole reserve grid.
- **P3 (the "would I buy now" rule is dominated).**
  - Let rule B3 hold iff its continuation value is ≥ c(R).
  - The optimal continuation is ≥ B3's continuation, and c > L (and c exceeds the expected queued sell value in V2, because L is increasing).
  - So whenever B3 holds, the optimal policy holds. B3's hold region is contained in the optimal hold region.
  - B3 is strictly worse whenever some reachable state has sell value < continuation < c.
  - **Correction to the heuristic:** the comparison should be continuation against *liquidation* value, not against buy cost. Its sunk-cost neutrality is right; its benchmark is biased towards selling early by the round-trip wedge.

## 3. Numerical results (expected executable proceeds on a 0.5 SOL stake)

| Policy | V1 (no seller queue) | Return | V2 (seller queue of 5 SOL ahead in E) | Return |
|---|---|---|---|---|
| Optimal (backward induction) | 0.499946 | −0.01% | 0.437166 | −12.57% |
| B1 sell now | 0.487578 | −2.48% (fees only) | 0.437166 | −12.57% |
| B2 fixed 2× marked target | 0.427744 | **−14.45%** | 0.379609 | **−24.08%** |
| B3 "would I buy now" | 0.487578 | −2.48% | 0.437166 | −12.57% |

**Readings:**
- **The fixed target is the worst policy in both variants.** Optimal management recovers 0.0722 (V1) and 0.0576 (V2) over it, about 12–14% of stake.
- In V1 the optimal policy turns a −2.48% fee-only exit into a near-fair −0.01%. In V2 the seller queue makes **immediate exit optimal from t = 0**: the queue risk dominates any information that could arrive later.
- The V1−V2 gap, **0.0628 (12.6% of stake), is the value of exit priority** in this model. On exit, as on entry, speed and queue position carry first-order value.
- **The optimal policy is not a pure belief threshold.** In the interior it sells when the posterior P(C) falls below a reserve-dependent level. Examples at t = 3: hold at R = 50, p = 0.527; sell at R = 50, p = 0.459; sell at R = 40, p = 0.119.

## 4. Counterexamples (smallest found by registered enumeration order)

- **CE-A (fixed target sells where holding is strictly optimal).**
  - V1, t = 4, history 1111 (four up moves), R = 65, belief P(C) = 3456/4039 ≈ 0.856, marked multiple 2.069.
  - B2 sells for 1.00571; holding is worth 1.06162.
  - The target fires at the point of strongest evidence of continuing demand. V2 gives the same state (0.98454 against 1.00195).
- **CE-B (marked ≥ 2× but executable < 2×).**
  - **Not found on the registered reserve grid** (step 5 SOL). The first grid point with marked ≥ 2 is R = 65 (marked 2.069, executable 2.011).
  - By P1 it exists for marked multiples in [2, 2/r) = [2, 2.0253), i.e. between grid points.
  - Reported as analytic existence. The grid was not refined after seeing results.
- **CE-C ("would I buy now" sells where holding is strictly optimal).**
  - V1 at t = 0: L = 0.487578 < optimal continuation 0.499946 < buy cost 0.511094. B3 exits at once and loses the whole management value.
  - V2: t = 1, history 1, R = 50, P(C) = 2/3: L = 0.56248 < 0.56737 < c = 0.63038.
- **CE-D (post hoc, not pre-registered; hypothesis only).**
  - At the curve floor (external R = 30) holding is optimal even when the thesis is clearly dead. Example: t = 4, history 0000, P(C) = 0.004, hold 0.2539 against sell 0.2198.
  - Liquidation value cannot fall further, so holding keeps a free option.
  - This contradicts a literal "thesis invalid → act" rule **in this model**. It depends on assumptions (no further downside below the floor, no time cost or opportunity cost of capital, no rug below the floor) and must be tested in a separate registration before any claim.

## 5. Data availability: can local pre-cutoff data identify queue capital?

- **Data.** `paths_r3.parquet` (15 Oct 2026, sha256 e8757bbb…): 3,084,591 wallet-level trades across 27,209 mints, with slot, index, sequence, wallet, side and SOL. Development data, before HOLDOUT-1. Script `gt/queue_capital_check.py`; output `gt/evidence/queue_capital_check_oct15.json`; 8.9 CPU s, read-only.
- **Verdict: yes, for a stated latency.**
  - Trades by other wallets that land in (a, a + L] give the buy capital and the seller queue ahead of a hypothetical decision at coin age a.
  - This is counterfactual: it ignores our own priority fee and treats ordering at 1 s resolution.
  - 4,471 within-mint slot inversions under seq order (D23) affect ordering within a second, not these windows.
  - **f10_rs alone cannot identify queue capital**, which agrees with ChatGPT.
- **What it shows (descriptive, one day, not calibration):**
  - **At launch.** Active coins (≥ 1 SOL of buys in the prior 10 s), 5 s latency: buys ahead p50 0.64, p90 11.4, p99 34.2 SOL; sells ahead p90 12.1 SOL.
  - **At age 60 s.** Active coins (2,206): buys ahead p90 4.4 SOL at 5 s latency and 1.7 SOL at 2 s. Across all coins, p90 is 0.2 SOL at 5 s.
  - **At age 300 s.** Active coins (421): p90 4.2 SOL at 5 s.
  - So GT-05's reversal window X ∈ (1.65, 18.93) SOL is reached mainly at launch, or in the most active decile at 60 s with multi-second latency. For most coins after the first minute, X ≈ 0 for a human-latency trader.
  - Seller queues are of the same order as buy queues, which supports V2's premise that exit priority matters.

## 6. Unresolved objections

- **E1:** two-regime, ±D moves; real demand is heavy-tailed. The structure of the result (target worst, queue-dominated exit, non-threshold policy) needs a robustness variant.
- **E2:** the V2 queue is regime-triggered and fixed at 5 SOL. In reality the queue is endogenous, since other holders run the same stopping problem: a war of attrition or preemption game. **This is the next game-theoretic proposition.**
- **E3:** all-or-nothing sales only. Partial sales, as in the guide's "sell the difference", have value under convex slippage. Not modelled.
- **E4:** p0, λ, the up-probabilities and D are not calibrated. The 15 Oct trade paths can estimate reserve-move distributions, but not the hidden regime directly.

## 7. Checkpoint and C01–C12

- **Branch:** M-GT/exit. Executable versus marked value, the fee wedge and seller-queue value are formalised.
- **Verification:**
  - Mathematical: P1–P3 proved.
  - Exact enumeration: dominance and wedge asserted.
  - Descriptive data check: one day.
  - No executable economic performance.

| Control | Status |
|---|---|
| C01 | Exit is where the guide locates skill; tested formally. |
| C02 | Optimal stopping, Bayesian filtering, AMM mechanics, a practitioner heuristic. |
| C03 | Challenges both the guide's rule and the fixed-target practice; ChatGPT's issue framing adopted, not merely followed. |
| C04 | Scoped to this model. |
| C05 | Exit rather than entry. |
| C06 | Theory did not wait for data. |
| C07 | 0.036 s + 8.9 s (data check) of 60 + read-only allowance; 2 variants. |
| C08 | Proofs, exact enumeration, descriptive data only. |
| C09 | Next: E2 (endogenous seller queue as a preemption game). |
| C10 | No infrastructure. |
| C11 | Earlier results untouched; holdout untouched. |
| C12 | CE-B found only analytically; CE-D labelled post hoc. |

**Stopping condition (ECP 11.5(1)):** the registered objective is met, with verification and preservation complete. The next proposition (E2) is a new registration, outside this issue's two-cycle budget.

---

## 8. Referee corrections (Issue #2, item 2; appended 1 Dec 2026, original text above preserved)

Evidence: `gt/gt06_corrections.py` imports the registered model unchanged; output `gt/gt06_corrections.json`; 0.07 CPU s.

**Defects recorded:**
- **D-G6-1:** in `gt/gt06_exit.py` the hold-region containment loop was literally `pass`. §2 P3 was asserted in prose only, never checked in code. **Fixed in the corrections script, not by editing the registered file.**
  - The check covers all 63 non-terminal states in each variant, for "B3 holds ⇒ optimal continuation ≥ sell value", with ties counted separately.
  - Result: 0 violations and 0 ties in both variants.
  - B3 holds in 7 of 63 states in V1, so the check is non-vacuous. In V2 B3 holds in no state, so the check is **vacuous**.
- **D-G6-2:** the V2 CE-C figure of 0.56248 is the **expected queued proceeds** p·L(R) + (1 − p)·L(R − S_q), not L(R) (L(50 + rs) = 0.59993). The inequality CE-C needs (sell value < continuation < buy cost) uses the variant's own sell value, so the counterexample stands with the label corrected.
- **D-G6-3:** "exit-queue priority value 12.6% of stake" (§3, L54) overstates what was shown.
  - The queue cost is exogenous and charged only at liquidation; it is not a persistent market path.
  - 12.6% is the **difference between two model variants**, not an empirical or general value of priority.

**Corrections to claims:**
- **C6.1 Strict value dominance.**
  - P3 gives weak dominance. A strict gap from the initial state needs a positive probability, *under the benchmark's own policy*, of reaching a state where its action has strictly positive advantage. A reachable state under some other policy is not enough.
  - Computed along B3's path: V1 probability 1 (B3 sells at t = 0, where holding is strictly better), so the gap is 0.012368. V2 probability 0, so the gap is exactly 0.
  - The performance-difference identity, gap = E_B3[Σ advantage], holds exactly in Fractions in both variants.
  - The V2 CE-C state (t = 1) is **not reachable under B3**, because B3 exits at t = 0. It therefore contributes nothing to B3's value gap.
- **C6.2 Scope of the Spyzer comparison.** B3 is a formalised **full-position** rule: hold everything iff continuation ≥ the cost to rebuy everything. The guide's advice is about *sizing*: sell the difference between the current holding and what you would buy now. P3 therefore does not refute that advice. Partial sales remain unmodelled (E3).
- **C6.3 Floor identifiability.**
  - On the registered grid (±5 moves, floor 30) the observed reserve path determines the move sequence uniquely for all histories. A censored down move at the floor appears as "unchanged at 30", which is distinguishable from an up move to 35.
  - The Bayes update by move label therefore equals the update from the observable reserve path. 13 floor states are visited.
  - If floor moves were not observable (for example, latent outflow absorbed by the floor), the posterior would differ. That case is not modelled.
- **C6.4 Reproduction.** All registered values (optimal, sell now, fixed target, B3 in V1 and V2) were reproduced exactly from the committed code.
