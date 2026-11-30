# RC02 — pre-registered specification v1 (30 Nov 2026)

Approved by Don 30 Nov 2026 with eight referee amendments (ChatGPT). This file is committed and pushed **before** any RC02 statistic is computed; the commit hash is the pre-registration timestamp. Supersedes the design details in `RC02-proposal.md` (kept unchanged as the original proposal). Changes after this point need a dated amendment below and a Ledger entry.

## Question
In Mayhem-agent coins, does participant behaviour after a price move depend on who caused the move, and do participants who buy after agent-caused rises see worse subsequent price paths? This is a behavioural study. It makes no executable-profit claim (D15 open) and no psychological claim (amendment 8).

## Data
- 15 Oct 2026 development table (`paths.parquet`), coins with at least one Mayhem-agent trade (`BwWK17…`).
- Agent trades = trades whose wallet is the agent vault. Participants = every other wallet.
- **Outcomes are computed on odd launch hours only.** Even hours are used only to check the pipeline and covariate balance code; no outcome on even hours is printed or read.
- Prospective confirmation later on recorder days that pass the completeness gate (canonical replay mode for paths, information mode for event detection).

## Definitions (fixed)
- Price p = R1/R2 after each trade. Each trade's Δlog p is attributed to its sender class.
- **Event at block b:** the total Δlog p over trades in blocks (b−10, b] is ≥ +10% (rise) or ≤ −10% (fall), and one class contributes ≥ 90% of the window's summed |Δlog p| → `agent` or `participant` event. Mixed windows are excluded and counted.
- **No-move control at block b:** total |Δlog p| over (b−10, b] < 1%, with at least one trade in the window.
- **Non-overlap (amendment 6):** within a coin, once a block is used as an event or control, the next 10 + N blocks cannot start another one. Events are taken first in time.
- **Response window:** blocks (b, b+N]. N = 25 primary; variants N = 10 and N = 100 (the only variants).
- **Participant response (P1):** participant buy SOL in the response window. Symmetry diagnostic: participant net sell SOL (sells − buys).
- **Subsequent price path (P2):** for each participant buy in the response window, log(p at min(t_buy + 600 s, graduation) / p just after the buy). If the curve graduates first, the last curve price is used and the buy is flagged; this is a price, not a liquidation value (amendment 5). Executable round trips are not computed in RC02.

## Covariates (amendment 3), measured over the 50 blocks before the event window
coin age; curve progress (real SOL); participant buy SOL; participant trade count (intensity); price trend (Δlog p); volatility (std of per-trade Δlog p); wallet concentration (Herfindahl of participant buy SOL); liquidity (virtual SOL reserve); agent trade count.

## Matching and comparability gate
- Coarsened exact matching on age bucket (0–2, 2–10, 10–60, 60+ min) × curve-progress quintile × pre-window participant-flow tertile × launch hour.
- Comparisons: agent-rise vs participant-rise (P2), agent-rise vs no-move control (P1), agent-fall vs no-move control and participant-fall vs participant-rise (symmetry diagnostic).
- Balance is checked on all nine covariates with standardised mean differences (SMD), weighting matched cells equally, **before outcomes are computed**. Gate: every |SMD| < 0.25. If any covariate fails, the affected prediction is reported as **inconclusive (groups not comparable)** and its outcome is not used for a verdict.

## Inference (amendments 4, 6)
- Unit: event (one per non-overlapping window). Repeated events within a coin and common market conditions are handled by permuting cause labels **within matched cells (which include launch hour)**, and by 95% confidence intervals from a **coin-cluster bootstrap** (2,000 resamples).
- One-sided directional tests, 2,000 permutations:
  - P1: Δ1 = mean participant buy SOL after agent rises − matched no-move controls. Prediction Δ1 > 0: supported only if Δ1_obs > the null's 95th percentile.
  - P2: D = mean subsequent log return of buys after agent rises − after participant rises. Prediction D < 0: supported only if D_obs < the null's **5th percentile**.
- Multiplicity: N = 25 is primary. The three N values are corrected with Holm's method within each prediction.

## Decision rules, per prediction (amendment 7)
| | Supported | Disproved within scope | Inconclusive |
|---|---|---|---|
| P1 | Holm-adjusted p < 0.05 at the primary N and coin-bootstrap 95% CI for Δ1 above 0 | 95% CI for Δ1 entirely below +10% of the control mean (any response is too small to matter), or entirely below 0 | otherwise, or comparability gate failed |
| P2 | Holm-adjusted p < 0.05 at the primary N and 95% CI for D below 0 | 95% CI for D entirely above −1 percentage point of log return (no meaningful disadvantage), or entirely above 0 | otherwise, or gate failed |

A non-significant result alone is not "disproved"; it is inconclusive unless the equivalence bound is met.

## Diagnostics (reported, no verdict)
- **Agent decision rule (amendment 1):** predict, block by block in agent coins, whether the agent trades and in which direction, from the observable state (age, progress, recent participant flow, recent Δlog p, volatility, the agent's own recent trades). Logistic regression on even hours, evaluated on odd hours (AUC against a label-shuffled baseline). Then test whether agent buy SOL in a window predicts participant buy SOL in the next N blocks after controlling for those observables (coefficient with coin-cluster CI). Balanced aggregate flow is not taken as evidence of uninformative trading.
- **Symmetry (amendment 2):** participant net selling after agent falls vs controls, and after participant falls vs participant rises.
- Counts: events by type, excluded mixed windows, flagged graduations.

## Barriers
Temporal integrity: event and covariate windows use trades up to block b only; response and outcome windows start after b. Zero-move check of the return measure. Fragility of headline numbers (top 1% / 5% of events removed, leave-one-block-of-hours-out). All variants and diagnostics listed in the results file.

## Interpretation (amendment 8)
Results are stated as observed behaviour ("participant buying after agent-caused rises was X"). Whether participants mistake the moves for demand, trade momentum knowingly, or are bots is not inferred from RC02.

## Amendments
### A1 — 30 Nov 2026, implementation clarifications (written before any outcome was computed)
- Selection order: within a coin, events are chosen first (earliest first, non-overlapping); no-move controls are then chosen from blocks not overlapping any event window or other control.
- No-move control: the summed |Δlog p| over (b−10, b] is below 1% (stricter than |net Δlog p| < 1%).
- Only blocks with at least one trade can be b.
- Estimates use ATT weights: each matched cell weighted by its number of treated events (agent-rise, or agent-fall for symmetry). SMDs for the comparability gate use equal cell weights, as specified.
- The 600 s horizon is measured with the trades' recorded timestamps (1 s resolution), not a slot conversion (D14).

### A2 — 30 Nov 2026, after the v1 comparability gate failed (no outcome computed or read)
- Result under v1: **all 12 comparisons failed the gate** (`rc02/balance_v1.json`). The largest imbalance in every comparison is the agent's own trade count in the 50 blocks before the window (SMD 0.48–0.65), then volatility for the control comparisons (0.66–0.87). Under v1, P1 and P2 are therefore **inconclusive (groups not comparable)**; that verdict is recorded and stands for v1.
- Change (outcome-blind design repair): matching cells additionally include tertiles of `cov_agent` and `cov_vol` (pooled ranks, as for flow). Everything else unchanged: gate threshold |SMD| < 0.25, tests, decision rules, variants.
- If a comparison still fails, it stays inconclusive; no further matching changes will be made in RC02.
