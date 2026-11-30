# RC03 — pre-registered specification v1 (30 Nov 2026): price paths after agent-caused rises

Approved by Don 30 Nov 2026 as a separate cycle following RC02, with ten requirements (ChatGPT referee). Committed and pushed before any RC03 statistic is computed. **RC02's results and its inconclusive P2 verdict are unchanged** (`RC02-results-v1.md`, Ledger L16); RC03 asks a different question against a different benchmark.

## Question
In Mayhem-agent coins, is the subsequent price path worse after an agent-caused rise than after a matched quiet moment, and are participants who buy in the 25 blocks after an agent-caused rise left in worse positions than participants who buy after a matched quiet moment? This is a price-path study; it makes no executable-profit claim (D15 open) and no claim about fading such rises.

## Data and status of the evidence
- 15 Oct 2026 dev table, agent coins, **odd launch hours** only, RC02's events at N = 25 (`rc02/events_N25.parquet`) and RC02's A2 matching cells. Comparison: `agent_rise` vs `control` (passed RC02's comparability gate).
- These data were already examined in RC01 and RC02. RC03 is exploratory confirmation on known data; **prospective replication on recorder data is required** before any trading use.

## Two levels (requirement 2)
- **E — event level (primary).** Entry at the price after the last trade in block b (the end of the event window); no participant has to buy. Unit: event. Free of selection on who buys.
- **B — buyer level (secondary).** Every participant buy in (b, b+25]; entry at that buy's post-trade price. Unit: buy, clustered by event and coin.
- **Selection (requirement 3).** Agent rises attract ~8× more buys than controls (RC02 P1), so the buyers after each are differently selected. Buyer-level comparability is checked on buyer characteristics before outcomes: buy size, blocks after b, whether the wallet had already traded this coin, and the wallet's number of earlier trades that day (all coins). Gate: |SMD| < 0.25 (event-cell weights). B is reported in two weightings: per buy, and per event (each event's buys weighted 1/n). If the gate fails, B is inconclusive and only E carries a verdict.

## Outcomes (fixed horizon, requirement 4)
Horizon H = 600 s after entry (RC01/RC02 value; no other horizon is computed). Prices are curve prices after each recorded trade; timestamps as recorded (RC02 A1).
- R: log(price at horizon / entry price) — **primary**.
- Downside diagnostics (requirement 5): P(R < 0); maximum adverse excursion MAE = min over the path of log(price / entry); 10th percentile of R; P(recover) = among paths that go below the entry price, the share that are back at or above it at any later point within H.

## Status of every path (requirement 6), all kept and counted
- `ok`: trades continue past the horizon point.
- `inactive`: no trade after entry up to the horizon; price unchanged (R = 0, MAE = 0). Kept.
- `graduated`: the curve completes before the horizon; the last curve price is used. Kept in the primary (it is an observed price); sensitivity excludes them, labelled as conditioning on a future event. Not a liquidation value (D15).
- `censored`: horizon after the end of the data. Excluded and counted (none expected).

## Inference
Permutation of the agent/control label within RC02's A2 cells (2,000), and coin-cluster bootstrap 95% CI (2,000), for the ATT difference D = agent-rise − control. One-sided prediction D < 0 for R (supported only if D below the null's 5th percentile). Diagnostics get estimates and bootstrap CIs, no verdict. Seed fixed.

## Minimum meaningful effect and decision rules (requirement 8)
- δ = 2.5 percentage points of log return: about one curve round-trip in fees (1.25% per side). A smaller disadvantage would not change what a trader should do once costs are counted.
- **Supported:** p < 0.05 and CI for D entirely below 0. Reported as **economically meaningful** only if the CI's upper bound is below −δ; otherwise "supported, below the meaningful threshold".
- **Disproved within scope:** CI for D entirely above −δ (no meaningful disadvantage), or entirely above 0.
- **Inconclusive:** anything else. Non-significance alone is not rejection.
- Same rules for B if its gate passes.

## Barriers
Temporal integrity (entry at or after block b; outcome uses only trades after entry); zero-move check (R = 0 for an unchanged path); fragility (top 1% and 5% of |R| removed, leaving out each block of hours); every status count reported; no variants.

## If the mechanism survives (requirement 10)
A separate trading-policy cycle would be proposed, with information-mode signals (real receipt delays), fees, failed transactions and liquidation mechanics (D15). Evidence against chasing agent rises would not establish that fading them is profitable; that is a different policy with its own test.

## Amendments
(none)
