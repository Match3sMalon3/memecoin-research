# RC05 — pre-registered specification v1 (30 Nov 2026): selection and abstention by observable agent exposure

Approved by Don 30 Nov 2026 (BL1). Committed and pushed before any RC05 statistic. One cycle, two predefined policy variants, free resources. October data are development data, repeatedly examined; prospective confirmation on recorder data is required.

## Question
Can a decision **not to trade**, made only from information visible at the entry decision, improve outcomes, and can it lead to a net-positive policy? Specifically:
- **H1:** abstaining from candidates with observable Mayhem-agent exposure improves net outcomes per trade.
- **H2:** among exposed candidates, the share of recent price movement made by the agent carries information beyond the binary exposure flag.

## Candidate universe (requirement 1)
- Every SOL-quoted bonding-curve coin launched 00–20 UTC on 15 Oct (`paths.parquet` with `R3`) with at least one trade at token age 120–600 s.
- **One decision time per coin:** a trade k drawn uniformly at random from that age window (fixed seed 20261130). The same candidate set and decision times are used by every policy. No other eligibility filter.
- Entry is executed by the RC04-B engine (corrected, D17 and D18) after the information delay; stake 0.5 SOL.

## Information at the decision (requirement 3)
Only trades up to and including k (the trade that is the decision point). Nothing after k is used for classification.
- **Exposure** M = 1 if the agent vault (`BwWK17…`) traded this coin at any trade ≤ k.
- **Agent dominance** D = agent share of summed |Δlog price| over trades in blocks (slot_k − 50, slot_k] (about 11 s); D = 0 if there was no price movement in that window.

## Policies (requirement 4: two variants, thresholds fixed now)
- P0 unfiltered: enter every candidate.
- **P1:** abstain if M = 1.
- **P2:** abstain if D ≥ 0.5.
- Comparators (requirement 5): P0; **random abstention** rejecting the same share of candidates as P1 (or P2), uniformly, 1,000 draws (expected value and the draw distribution reported); **no trading** (0).

## Exit and execution (requirement 6)
One frozen exit for everything: RC01 v1.1's locked rule at our delay class (SL 15%, TP 300%, time stop 15 s; X2 in RC04-B). Engine configuration = RC04-B primary: workspace delay distribution, +2 execution blocks, end-of-block state, liquidity *fails*, stochastic failures on, PumpSwap fee 1.25%. Sensitivities (no verdict): Mac delay distribution; no stochastic failures; capped liquidity (hypothetical).

## Outcomes reported (requirement 7)
For every policy: net SOL per candidate (abstentions count 0), net SOL per executed trade, acceptance rate, capital utilisation (mean holding time × stake / 600 s, per candidate), entry and exit attempt counts and failures, unsold inventory at the end, P(loss), 10th percentile, worst 1%, absolute net expectancy per trade. Coin-bootstrap 95% CIs (2,000).

## Primary tests and decision categories
δ = 0.0125 SOL per trade (two fee sides on 0.5 SOL). Categories for a difference with CI [lo, hi], mutually exclusive as in RC04-B A1: *meaningful improvement* lo > δ; *positive but small* 0 < lo ≤ δ; *rejected* lo ≤ 0 and hi < δ; *inconclusive* lo ≤ 0 and hi ≥ δ.
- **H1:** Δ1 = mean net per trade of P1's accepted candidates − mean net per trade of P0. (Equivalently the per-trade selection value against random abstention, whose expected per-trade result equals P0's.)
- **H2:** Δ2 = among exposed candidates (M = 1), mean net per trade with D < 0.5 − with D ≥ 0.5.
- P2's per-trade difference vs P0 is reported with the same categories (secondary).
- **Net-positive policy (the objective):** a policy is an *edge candidate* only if its mean net per executed trade has lo > 0. If no policy has positive expectancy, the best policy within scope is **no trading**, and that is stated as the result.
- Note: because P0's expectancy is negative, abstaining from anything raises net per *candidate* mechanically; selection value is therefore judged per *trade* and against random abstention, not per candidate.

## Barriers
Information timing: assert that M and D use only trades ≤ k and that entry executes after k + delay. Engine tests (`rc04/tests_engine.py`) must pass. Fragility of Δ1 and Δ2 (top 1% / 5% removed, leaving out each block of hours). Even launch hours: acceptance rates and engine status counts only, no outcomes.

## Interpretation
H1 or H2 support shows that a visible state predicts worse outcomes on this day; it does not show a profitable policy unless the edge-candidate rule is met. No psychological claims.

## Amendments
(none)
