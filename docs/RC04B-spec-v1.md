# RC04-B — pre-registered specification v1 (30 Nov 2026): agent-rally exit vs locked exits

Follows RC04-A ("plausibly accessible", `RC04A-results-v1.md`). Committed before any RC04-B statistic. RC01 v1.1 frozen parameters are used unchanged. October data are development data; prospective replication is required.

## Question
On identical entries and one corrected execution engine, does exiting when an agent-caused rise is detected beat (a) the fixed 600 s hold, (b) RC01's locked stop/take-profit/time exit, and (c) a random-time exit, in net SOL per entry, and is its absolute net expectancy positive?

## Entries (identical for every exit)
- **E0**: RC01's frozen entry (age 120–600 s, ≥ 2 SOL non-agent buying in 10 s, rising, creator not sold), all coins.
- **ER**: one random trade per agent coin in the same age window (fixed seed), as a holder population that does not depend on E0's filter.
- Stake 0.5 SOL; entry in information mode at the measured delay (below), executed at the end-of-block state.

## Exits (maximum hold 600 s for all)
- X1 fixed 600 s; X2 RC01 v1.1 frozen SL/TP/time (1-block parameters for delays ≤ 1 block, else the 4-block parameters, as in RC01); X3 random time, uniform in (entry, 600 s), fixed seed; **X4 agent-rally exit**: sell at the first agent-caused rise after entry (RC02 rule: ≥ +10% in 10 blocks, ≥ 90% agent-attributed), else fixed 600 s.
- One rule, no variants, no parameter search.

## Execution engine (common to all exits)
- Information delay per decision drawn from the measured workspace distribution (primary) and from the Mac quantile distribution; fixed 1.6 s and 13.2 s sensitivities; plus 2 execution blocks.
- Fees 1.25% per side, 0.001 SOL per transaction attempt.
- **Liquidity**: proceeds capped at real SOL + own SOL; "fails" bound: a sale whose quote exceeds it fails and is retried each block until it can be paid or the hold ends.
- **Failed transactions**: per-attempt failure probability set to the 15 Oct failure share of participant curve sells in the same coin type (agent / non-agent coins), from the upstream failed rows; each failure costs its attempt fee and one block of delay. Sensitivity: no failures.
- **D15**: positions whose curve completes before execution are sold into the coin's own PumpSwap migration pool (`migration_pool` = true) at the first pool state after execution, constant product with 0.25% pool fees (LP 0.20% + protocol 0.05%, official docs). If no pool state is available within the hold, the bounded treatment applies (last curve mark / total loss) and is reported.

## Endpoints
- Primary: paired difference X4 − X2 in net SOL per entry, odd launch hours, coin-bootstrap 95% CI; X4 − X1 and X4 − X3 secondary.
- **Absolute net expectancy** of X4 (and of every exit) per entry with CI. Relative improvement alone is not an edge.
- Downside: P(loss), 10th percentile, worst 1%.
- Even hours: engine and barrier checks only, no outcome read.

## Decision rules
- **Exit improvement supported**: X4 − X2 CI lower bound > 0 on E0 and on ER, under the primary delay and both liquidity bounds.
- **Edge candidate**: additionally X4's absolute net expectancy CI lower bound > 0 on the same entries. Only then a prospective paper test is proposed.
- **Disproved within scope**: X4 − X2 CI upper bound < +0.0125 (less than one fee side) on both entry sets.
- Otherwise inconclusive.

## Barriers
RC01 v1.1 timing tests extended to X3, X4, retries and pool liquidation; zero-move round trip through both venues; leakage null by shuffling rally detection times within coins (100 runs); fragility (top 1/5% removed, leave hour blocks out); every status counted.

## Amendments
(none)
