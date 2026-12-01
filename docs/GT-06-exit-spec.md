# GT-06 — Exit timing as finite-horizon optimal stopping (registration)

CRP v1.0 + ECP v1.0. Registered by Claude on 1 Dec 2026, before any calculation, per GitHub issue #1. Branch: M-GT/exit. This is the principal exit problem, not an entry sweep.

## Source

Spyzer, *A complete (meme)coin guide*, ch. 9, pp. 76–77, read from Don's uploaded PDF. Paraphrased:
- Write down why you buy and what would make you sell.
- Hold while the original thesis is intact; act when it is not.
- A launch thesis expires and must be re-underwritten.
- The key management question is whether you would buy the coin now and how much. The difference between what you would buy now and what you hold is what you should sell.

These are the author's claims about practice, **not verified profitability**.

## Formalisation

**Hidden regime.**
- θ_t ∈ {C (demand continuing), E (exhausted)}, with P(C at t=0) = p0 = 1/2.
- C → E with hazard λ = 1/5 per period; E is absorbing.

**Observable reserve, the noisy signal.**
- Each period the external virtual SOL reserve moves by +D or −D, with D = 5.
- P(up | C) = 3/4 and P(up | E) = 1/4. The regime transition happens before the move.
- Floor at R = 30 (no real SOL), where a down move leaves R at 30. Graduation is not reached (max 45 + 30 < 115).
- The belief p_t = P(C | history) is updated exactly by Bayes.

**Position.**
- Stake s = 1/2 SOL entered at w0 = 45, fee retention r = 79/80 each side, k = 30 × 1.073e9.
- Tokens Q = k·r·s/(w0(w0 + r·s)). Own contribution folded into the reserve: R_t = external + r·s.

**Values.**
- Executable liquidation value at reserve R: L(R) = r·[R − k/(k/R + Q)].
- Marked value: M(R) = Q·R²/k (spot price × Q, no fee or slippage).

**Variant V1 (no queue).** A sell decided at t executes at R_t.

**Variant V2 (competing seller queue / adverse delay).** If the regime is E at t, other holders' sells of S_q = 5 SOL execute ahead of ours. Execution is at max(30 + r·s, R_t − S_q), floored at our own contribution. If C, execution is at R_t. The regime is hidden, so the expected sell value is p_t·L(R_t) + (1 − p_t)·L(max(·)).

**Horizon.** N = 6 periods; forced sale at N.

## Policies compared

- **Optimal:** backward induction over all 2^N histories, sell iff Sell_t ≥ E[V_{t+1}].
- **B1 sell now** (t = 0).
- **B2 fixed target:** sell at the first t with marked multiple M(R_t)/s ≥ 2, else at N.
- **B3 "would I buy now" (Spyzer, formalised):** hold iff the continuation value of the held position ≥ the fee-inclusive cash needed to buy the same Q tokens now. Buy cost: c(R) = (k/(k/R − Q) − R)/r. If k/R ≤ Q the rule cannot buy, and it sells.

## Exact decision criterion and endpoints

- Expected executable proceeds per policy, exactly in Fractions, plus the optimal policy's sell region.
- **Primary:** the optimal value minus each benchmark (≥ 0 by construction; strict gaps reported).
- **Counterexamples (smallest found by enumeration over t ≤ N, histories in lexicographic order):**
  - **CE-A:** a state where B2's target triggers a sale while holding is strictly optimal.
  - **CE-B:** a state where marked multiple ≥ 2 but the executable value is < 2s.
  - **CE-C:** a state where B3 sells but holding is strictly optimal (the fee/slippage wedge between buy cost and liquidation value).
- **Analytic statement to verify:** since c(R) > L(R) for every Q > 0, B3's hold region is contained in the optimal hold region. B3 is weakly dominated and strictly dominated whenever some state has L < Cont < c.

## Budget and stopping

- At most two variants, 60 CPU s, exact enumeration, no data, no holdout, no paid resources.
- Stop at verified commit + ledger. A failure of any expected inequality is reported, not tuned.
- Parameters are illustrative, not calibrated.
