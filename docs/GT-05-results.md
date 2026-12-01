# GT-05 — Does the GT-04 strategic reversal survive curve mechanics? (results)

CRP v1.0 + ECP v1.0, 1 Dec 2026. Executed by Claude against spec `docs/GT-05-spec.md` (registered by ChatGPT at 2ddfd5e). Code `gt/gt05.py` is an independent implementation in exact `fractions.Fraction` arithmetic and does not import ChatGPT's verifiers. Output: `gt/gt05_results.json`. CPU: 0.11 s (registered grid) + 10.37 s (follow-on checks) = **10.5 s of 60**. No data, no holdout, no paid resources.

## 1. Reproduction of the committed verifiers (actual reruns, not trusted claims)

| File | git blob | Exit | Output |
|---|---|---|---|
| `gt/verify_gt01_gt03.py` | 28ff8759 | 0 (all assertions pass) | `gt/evidence/verify_gt01_gt03_rerun_20261201.json` |
| `gt/verify_gt04.py` | c7f23895 (matches GT-04-results claim) | 0, 4.2 CPU s | `gt/evidence/verify_gt04_rerun_20261201.json` |

## 2. Independent verification of GT-04 (my own enumeration)

At δ = 3, u = 1/2 (additive penalty in G only), my exact values reproduce ChatGPT's GT-04 table exactly:

| t | V_obs | V_blind | U_F | Policy |
|---|---|---|---|---|
| 0 | 3/125 | 0 | −51/200 | high, F-out |
| 1/4 | 0 | 0 | −717/4000 | abstain |
| 1/3 | 0 | 0 | −77/500 | abstain |
| 1/2 | 0 | 0 | −207/2000 | abstain |
| 3/4 | 81/5000 | 0 | −111/4000 | high, F-in |
| 1 | 21/625 | 0 | 6/125 | high, F-in |

The no-trade interval endpoints 5/22 and 15/29 are exact roots. **The nonmonotonicity and the state-information versus execution-cost distinction are verified.**
- At t = 0, the fast action is independent of the state (g = h), yet V_obs > V_blind.
- Observing the fast player's *absence* reveals that no queue penalty applies. That is execution-cost information, not state information.
- The distinction holds in the physical model too (§4).

## 3. GT-05 setup as executed (spec values; illustrative, not calibrated)

- x = 45, z_G = 90, z_B = 30, r = 79/80, π = 1/20, own precision q = fast precision q_F = 4/5, u = 1/2.
- t ∈ {j/100 : j = 0…100}, X ∈ {0, 5, 10, 15, 20}.
- **Infinitesimal stake:** return = r²(z/w)² − 1, with w = x when the fast player is out and w = x + X when in. **Penalties in both states.**
- **Finite stake 1/2 SOL:** exact GT-03 swap with k = 30 × 1.073e9, own contribution folded into the terminal reserve. Two independent proceeds expressions agree exactly.
- **Checks asserted for every cell:**
  - entry and terminal below graduation (R1 = 115.005);
  - gross sale ≤ real SOL (R − 30);
  - tokens held ≤ tokens outstanding;
  - fee-only round trip = r² − 1 exactly (−0.02484375) in both variants.
- **Fast-type checks:**
  - Informed fast entering at x: EV on high +0.0364 (finite +0.0271), EV on low −0.5216. **The informative strategy is individually rational.**
  - Random type: EV −0.393. **It is not a best response.** It is an exogenous losing population whose funding is unmodelled, flagged as in GT-04.
- All 16 deterministic policies are enumerated per (t, X). The positive-part identities V_obs = Σ max(0, J) and V_blind = Σ_s max(0, J_s0 + J_s1) are asserted exactly. Low-signal cells are ≤ 0 everywhere.

## 4. Results (primary endpoint)

**Strict value of observation:**

| X | Infinitesimal: t-values with V_obs > V_blind (of 101) | Finite |
|---|---|---|
| 0 | 94 | 96 |
| 5 | 78 | 75 |
| 10 | 49 | 46 |
| 15 | 24 | 21 |
| 20 | 7 | 5 |

**Reversal (profitable → no trade → profitable as t rises):**

| X | Reversal? | ρ1 (infinitesimal) |
|---|---|---|
| 0 | no | 1.078 |
| 5 | **yes** | 0.701 |
| 10 | **yes** | 0.478 |
| 15 | **yes** | 0.332 |
| 20 | **no** | 0.231 |

The finite variant gives the same pattern.

**Verdict:**
- The **GT-04 reversal survives physically admissible both-state curve payoffs for intermediate queue shocks**. It is **absent at the registered primary X = 20**.
- At X = 20 the elimination half survives: profitable only for t ≤ 0.06 (infinitesimal) or 0.04 (finite), then never restored.
- Example at X = 10 (infinitesimal):
  - V_obs = 0.00419 at t = 0 (high, F-out);
  - 0 for t ∈ [1/4, 1/2];
  - 0.00963 at t = 3/4 and 0.02458 at t = 1 (high, F-in).

## 5. Analytic condition (general a, b, δ_G, δ_B; derived, not tuned)

**Definitions.**
- Baseline gain A0 and loss B0 (fast out). Penalised A1 = A0 − δ_G and B1 = B0 + δ_B (fast in).
- ρ_f = π q A_f / [(1 − π)(1 − q) B_f]: the odds-weighted profitability of the high-signal cell.
- Both high-signal cells are linear in t.

**Roots:**
- t_out = (ρ0 − 1)(1 − u) / [(q_F − u)ρ0 + (q_F + u − 1)]
- t_in = (1 − ρ1) u / [(q_F − u)ρ1 + (q_F + u − 1)]

valid for q_F > u and q_F + u > 1.

**Theorem.** A no-trade interval between two profitable regimes exists iff 0 < t_out < t_in ≤ 1.

**Special case u = 1/2, q_F = 4/5.** t_out = (5/3)(ρ0 − 1)/(ρ0 + 1) and t_in = (5/3)(1 − ρ1)/(1 + ρ1). The condition reduces to:

**1/4 < ρ1 < 1/ρ0 < 1**, i.e. ρ0 > 1, ρ0ρ1 < 1 and ρ1 > (1 − q_F)/q_F.

**Checks:**
- GT-04's additive case: ρ0 = 25/19, ρ1 = 10/19 gives t_out = 5/22 and t_in = 15/29.
- The general form agrees with direct sign enumeration on 2,000 random rational (u, q_F, ρ0, ρ1) cases, with 0 disagreements (cases within 1/200 of a boundary excluded because of grid resolution).
- The theorem's prediction equals the enumerated reversal at every X in both variants (asserted in code).

**Physical boundary (infinitesimal).** ρ1(X) = K is linear in v = 1/w², so v = (K + c)/[r²(c z_G² + K z_B²)] with c = πq/((1−π)(1−q)). This gives the exact reversal region **X ∈ (1.6487, 18.9320) SOL**:
- w² = 503281822815/231276992 at the lower end (ρ0ρ1 = 1);
- w² = 9155547/2240 at the upper end (ρ1 = 1/4).

**Interpretation:**
- The reversal needs the fast player's entry to cost enough that copying is unprofitable at low informativeness: ρ1 < 1/ρ0.
- But not so much that full informativeness cannot rescue it: ρ1 > (1 − q_F)/q_F.
- Penalties in both states shrink ρ1 faster than a G-only penalty (B1 rises as A1 falls). That is why the window closes at about 19 SOL rather than persisting.

## 6. Follow-on: minimum own-signal quality (same model)

Cells are linear in t, so the best case is at t = 0 (F-out, likelihood ratio 1) or t = 1 (F-in, ratio 4).
- **F-out at t = 0:** q* = (1−π)B0/(πA0 + (1−π)B0) = **0.7877** (finite 0.7907), independent of X. This is the minimum quality of a *stand-alone* edge.
- **F-in at t = 1:** q* = 0.481, 0.588, 0.677, 0.751 and 0.812 at X = 0, 5, 10, 15 and 20.
  - Below 0.5 at X = 0 the "edge" is the informed fast player's information: following an informed player is profitable when following is cheap.
  - **This is not own expertise.** Physically meaningful own-skill threshold: q ≥ 0.788.

## 7. Economic magnitude (honest scale)

At t = 0 the value is 0.0042 per unit stake per opportunity (finite 0.0031). The trade happens in (high, F-out), probability 0.115, so the return is about 2.7% per trade. At the 0.001 SOL per-transaction cost used in RC05 (0.4% of a 0.5 SOL round trip, about 0.0005 per opportunity) it stays positive, but small.

All parameters are illustrative. **No empirical claim and no trading claim.**

## 8. Objections and limitations (unresolved, for the referee)

- **O1:**
  - Terminal external reserve z is fixed regardless of fast action and queue X, so capital ahead of S is implicitly *held* to the horizon.
  - If fast entrants sell before S (snipers dumping), the terminal reserve depends on f and the race to exit dominates.
  - This is the bridge to the exit model below, and the largest unmodelled force.
- **O2:** z_B = 30 means zero real SOL. Infinitesimal exit in B is defined only as the limit; the finite variant is feasible only because S's own contribution is the sole real SOL.
- **O3:** the random fast type loses 0.39 per entry and is not an equilibrium type. Whoever funds it is outside the model.
- **O4:** observation is free and instantaneous. In practice waiting to observe is itself what creates X, so X and observability are not independent.
- **O5:** ρ0 = 1.078 is barely above 1. The base trade is marginal and conclusions are sensitive to π, z_G and z_B, which are uncalibrated.

## 9. Checkpoint and C01–C12

- **Branch:** M-GT entry. **Verification:** exact enumeration, closed-form theorem and random check. Mathematical/synthetic only.
- **New knowledge:**
  - GT-04's mechanism is physically admissible on a bounded queue window.
  - Its existence condition is the exact inequality 1/4 < ρ1 < 1/ρ0 < 1.
  - Execution-cost information survives without state information.
- **Counterexample:** the registered X = 20 shows no reversal.

| Control | Status |
|---|---|
| C01 | Advances M-GT (observation of others vs own inference). |
| C02 | AMM and Bayesian game mathematics. |
| C03 | Independent implementation; challenge in §8. |
| C04 | Scoped: illustrative states only. |
| C05 | Physical both-state representation. |
| C06 | No data needed. |
| C07 | 10.5 / 60 CPU s, 2 variants. |
| C08 | Mathematical + synthetic, no empirical. |
| C09 | Next: exit model (executed in the same session, `docs/GT-06-exit-results.md`). |
| C10 | No infrastructure. |
| C11 | GT-01–04 documents unchanged; holdout untouched. |
| C12 | Absent reversal at primary X reported; magnitudes stated. |

The same agent wrote and checked this; ChatGPT's referee review is pending.

---

## 10. Referee corrections (Issue #2, item 1; appended 1 Dec 2026, original text above preserved)

Evidence: `gt/gt05_corrections.py`, output `gt/gt05_corrections.json`, 0.31 CPU s, exact or symbolic arithmetic.

**C5.1 The strictness of the theorem is corrected.**
- §5 stated reversal iff 0 < t_out < t_in ≤ 1. That is wrong at the boundary.
  - If t_in = 1, the payoff at t = 1 is exactly zero, so positivity is not restored.
  - If t_out = t_in, the zero set is a single point, not an interval of positive width.
- **Corrected statement:** under assumptions A1–A4, a positive-width no-trade interval followed by a restored, strictly positive payoff within t ∈ [0, 1] exists iff **0 < t_out < t_in < 1**.
- Special case u = 1/2, q_F = 4/5: **1/4 < ρ1 < 1/ρ0 < 1**, all strict. The ρ1 = 1/4 endpoint is excluded, consistent with the open X-window (1.6487, 18.9320).
- The code's detection used strict positivity, so the registered results are unaffected. None of the 10 registered cases is degenerate:
  - X = 20 has t_in = 1.041 (infinitesimal) and 1.046 (finite), so payoff is never restored.
  - X = 0 has t_in < 0.

**C5.2 Domain assumptions, now explicit:**
- A1: π, q, q_F ∈ (0, 1) and u ∈ (0, 1).
- A2: A_f > 0 and B_f > 0 (strictly positive gain in G and loss in B, both fast actions).
- A3: q_F > u and q_F + u > 1.
- A4: both low-signal cells are ≤ 0 for all t. This was asserted on the registered grid; for general parameters it is an assumption.

**C5.3 Proof replaces evidence by sampling.**
- With the common positive factor (1 − π)(1 − q)B_f removed, H_out(t) = ρ0(1 − g) − (1 − h) and H_in(t) = ρ1 g − h are linear in t.
- sympy confirms slope(H_out) = −[(q_F − u)ρ0 + (q_F + u − 1)], which is < 0 under A2–A3, and slope(H_in) = +[(q_F − u)ρ1 + (q_F + u − 1)] > 0. sympy also confirms the roots.
- Under A4, V_obs = c_out·max(0, H_out) + c_in·max(0, H_in) with positive constants c_out, c_in. So V_obs > 0 exactly on [0, t_out) ∪ (t_in, 1], and V_obs = 0 on [t_out, t_in] when t_out ≤ t_in. That proves C5.1.
- The 2,000-case random-grid agreement in §5 is retained only as a numerical check, **not as proof**.

**C5.4 Per-entry versus per-opportunity fast EV.** §3 reported conditional values per entry. Per opportunity:

| Type | Per entry (infinitesimal / finite) | Per opportunity (infinitesimal / finite) |
|---|---|---|
| Informed, enters on h, P(h) = 0.23 | +0.03640 / +0.02712 | +0.00837 / +0.00624 |
| Random, enters with probability 1/2 | −0.39324 / −0.39142 | −0.19662 / −0.19571 |

**C5.5 The ~79% threshold is not universal.**
- q* = B0(1 − π)/(π A0 + (1 − π) B0), which is specific to the assumed prior, payoffs and symmetric signals.
- With the same payoffs, q* = 0.951, 0.788, 0.637 and 0.369 for π = 1/100, 1/20, 1/10 and 1/4. Below 1/2 the threshold is degenerate: entering on any signal is profitable.

**C5.6 "Copying" was the wrong word.**
- The (own h, fast in) cell at t = 1 uses a posterior that **combines** the observed informed action with the participant's own signal.
- At X = 0 and q = 0.481 the combined posterior is 0.1633, against 0.1739 from the fast action alone. EV is −0.00054, so the cell is at break-even.
- Profit below the stand-alone threshold is information aggregation, not necessarily imitation.

**C5.7 Objection O1 is restated.**
- A fixed terminal external reserve does not logically imply that fast holders never sell. Compensating flows from other participants can produce the same endpoint.
- The correct statement: the model fixes the terminal reserve independently of the fast action and does not model *who* provides the terminal flow.
