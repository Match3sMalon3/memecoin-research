# RC04-A — pre-registered specification v1 (30 Nov 2026): accessibility of selling into agent-caused rises

Approved by Don 30 Nov 2026 as the first part of RC04 (A: accessibility; B: policy test, only if A finds a plausible accessible opportunity). Committed and pushed before any RC04-A statistic. RC03's verdicts (event level supported, buyer level inconclusive) are unchanged. October data are development data; prospective replication is required.

## Question
After an agent-caused rise, how fast does the gain disappear for a holder who wants to sell, and how much of it is left by the time our information arrives and our sale executes?

## Events
RC02's `agent_rise` events at N = 25 (≥ +10% in 10 blocks, ≥ 90% agent-attributed), 15 Oct, agent coins, **all launch hours**, reported separately for even and odd hours. Detection time = end of block b. No parameter is chosen in RC04-A.

## The holder and the value measured (requirement 2)
- A hypothetical holder bought 0.5 SOL of the token at the state just before the event window (last trade before block b−10): tokens T after the 1.25% fee.
- V(t): **full-position liquidation value**, SOL received for selling all T into the curve state at time t, net of the 1.25% fee and 0.001 SOL transaction cost, including the position's own price impact (RC01 v1.1 formula, end-of-block state).
- References: V_pre (value at the pre-window state), V_peak (end of block b), V_hold (state 600 s after b, RC03 horizon).

## Delay scenarios (requirements 1, 4)
- Information delay τ after the end of block b: 0, 0.5, 1.6, 5, 13.2 and 30 s.
- Execution delay, separately: +2 blocks (primary) and +5 blocks.
- Seconds are converted to blocks at 0.2163 s per slot (measured on 15 Oct, D14); the dataset's 1 s timestamps cannot resolve sub-second delays. Execution at block E = b + blocks(τ) + execution blocks, at the state after the last recorded trade with slot ≤ E.
- **Measured-distribution scenario:** τ drawn per event from the empirical receipt delays recorded in Claude's two-connection test (29 Nov, `prospective/claude_workspace/2026-11-29/two_conn`, receipt time minus block time; block time has 1 s resolution). Don's Mac test is available only as quantiles (p10 0.69, p50 1.64, p90 13.19, p99 19.53 s) and is used as a piecewise-linear distribution, labelled approximate. **All October scenarios are hypothetical sensitivities**: no receipt timestamps exist for 15 Oct.

## Measurements (requirements 3, 6)
For each scenario:
- Share of events already **reversed at information time** (V at b + τ ≤ V_pre) and **at execution** (V(E) ≤ V_pre).
- Captured gain G = (V(E) − V_pre) / 0.5 and advantage over holding A = (V(E) − V_hold) / 0.5, both per unit of stake: mean, median, 10th/90th percentiles, coin-bootstrap 95% CI for the mean.
- Distribution across events and across coins (per-coin mean A): quantiles, share of coins with mean A > 0.
- Decay curve: median (V(b + k blocks) − V_pre)/0.5 for k = 0…150.
- Status: `ok`, `graduated` (curve completed before E: cannot sell on the curve; reported under both D15 bounds, last curve mark and total loss), `censored` (excluded, counted).

## Decision rule for proceeding to RC04-B (fixed now)
- **Plausibly accessible** if, at τ = 1.6 s with +2 execution blocks, the coin-bootstrap 95% CI lower bound of mean A exceeds +0.025 (a round trip in fees) under both D15 bounds.
- **Not accessible within the measured infrastructure** if that lower bound is ≤ +0.025 at τ = 1.6 s and also in the measured-distribution scenario. The policy is then recorded as such, and work moves to a materially different hypothesis.
- If it clears only at τ ≤ 0.5 s, the verdict is "accessible only with faster infrastructure than measured".

## Adversarial verification first (requirement 5)
Before the measurements are read: re-fetch from canonical blocks the trades of at least three of RC03's most extreme agent-rise paths and check (a) reserve units and values against the dataset's R1/R2, (b) ordering (transaction position) against the dataset's order, (c) the Mayhem mechanics (agent trades move virtual SOL by more than the SOL paid; participant trades follow constant product), and (d) quote consistency: participant trades' recorded token amounts against the quote our formula gives from the prior state. Any failure stops RC04-A as "implementation defective".

## Amendments
### A1 — 30 Nov 2026, after the adversarial verification and before any RC04-A measurement
- Verification (requirement 5) **passed** (`rc04/verify_extremes.json`, `verify_sells.json`): on RC03's four most extreme paths, canonical blocks give the same events, order and side, R1/R2 exactly (0 error), participant buy and sell quotes from constant product to within 1e-7, and agent trades moving virtual SOL 18–366× the SOL paid.
- New finding: in Mayhem curves the virtual SOL reserve can exceed the **real** SOL held by hundreds of SOL; real SOL fell to 0.12 SOL, and in two of four coins a 0.5 SOL position's quote exceeded the real SOL at many states. Such a sale cannot be paid in full.
- Data added: real SOL reserve `R3`, `seq`, fees, from upstream revision d4ff21c (`data_build/add_real_reserves.sql`); its landed rows equal our preserved copy on all 12 shared columns.
- **Liquidity treatment** (unavailable liquidity): the curve can pay out at most its real SOL plus the holder's own 0.5 SOL that the hypothetical buy added. Two bounds: *capped* (proceeds = min(quote, R3 + 0.5·(1−fee))) and *fails* (proceeds = 0 at any state where the quote exceeds that, i.e. the sale must wait). All measurements are reported under both.
- **Decision rule** for RC04-B now requires the CI lower bound of mean A > +0.025 under both D15 bounds **and** both liquidity bounds.
