# RC04-B results — agent-rally exit vs locked exits (30 Nov 2026)

Spec: `docs/RC04B-spec-v1.md` (c13b81d) with amendment A1 (f62a41c), both before outcomes. Engine, tests and even-hour duration distribution committed (24e65a3) before the first odd-hour run. First odd run was **implementation defective** (D17, PumpSwap units; preserved in `rc04/defective_D17/`, fixed 10816e7). Code: `rc04/engine.py`, `tests_engine.py` (11/11 pass), `run_b.py`, `summarize_b.py`; outputs `rc04b_odd.parquet`, `rc04b_summary.json`. Odd launch hours of 15 Oct: developmental evidence on repeatedly examined data, not confirmation.

## Engine facts established before the run
- **Contract liquidity rule:** of 2,124,417 landed curve sells on 15 Oct, none paid more than the curve's real SOL at that moment; sells above it fail (the docs: real SOL decreases by the amount paid). Capped or partial sales are not possible, so the "fails" bound is primary and "capped" is hypothetical.
- **Stochastic failures (A6):** slippage-type failures (custom 6002/6003/6042) of participant curve trades, by side, coin type and volatility tertile: sells 1.3–21%, buys 1.3–43% per attempt. Liquidity overflow failures (6024) are handled deterministically; other errors excluded as not applicable to a correctly built transaction.
- **PumpSwap:** each graduated coin has exactly one migration pool (750/750). Pool sale amounts match constant product only with quote reserve r2 + r3 (median deviation 4e-7), so the documented fees (0.25% + an assumed 0.05% creator fee, A7) are applied on top. Pool state at execution = reserves before the first pool trade after the execution block. Not re-verified against canonical PumpSwap transactions (open).

## Primary results (workspace delay distribution, +2 execution blocks, liquidity fails, failures on)
Net SOL per 0.5 SOL entry, coin-bootstrap 95% CI.

**ER — one random holder per agent coin (2,133 entries; 63 entries never filled)**
| Exit | Net per entry | P(loss) | 10th pct | Unsold at end | Pool exits |
|---|---|---|---|---|---|
| X1 hold 600 s | −0.160 (−0.170, −0.150) | 99% | −0.498 | 178 | 79 |
| X2 RC01 locked (SL 15%, TP 300%, 15 s) | **−0.071** (−0.078, −0.064) | 94% | −0.218 | 126 | 7 |
| X3 random time | −0.144 (−0.153, −0.135) | 98% | −0.493 | 182 | 59 |
| X4 agent-rally exit | −0.087 (−0.095, −0.080) | 89% | −0.345 | 143 | 19 |
| X5 duration-matched random | −0.136 (−0.145, −0.126) | 97% | −0.487 | 165 | 51 |

Paired: X4 − X2 = −0.016 (−0.024, −0.008) → **rejected**; X4 − X5 = +0.049 (+0.039, +0.058) → **meaningful improvement**; X4 − X1 = +0.073. The rally detector fired in 34% of positions.

**E0 — RC01's frozen entry (339 entries, mostly normal coins)**: X4 fired in 1% of positions, so X4 is close to holding. X4 − X2 −0.030 (−0.071, +0.017) inconclusive; X4 − X5 −0.002 inconclusive. Absolute: X2 −0.018 (−0.031, −0.0004); X4 −0.047.

## Robustness (all eight configurations, ER)
X4 − X2 is **rejected in every configuration** (−0.010 to −0.029). X4 − X5 is a meaningful improvement in every configuration except 13.2 s fixed delay, where it is positive but small (+0.019). Absolute net of every exit is negative in every configuration. The capped (hypothetical) liquidity bound roughly halves X4's loss (−0.046), showing how much the unpayable-quote problem costs. Fragility: X4 − X2 stays negative with the top 1% or 5% removed and with each block of hours left out.

## Verdicts (A1 decision categories)
- **Signal-specific exit improvement: not supported.** It needs X4 − X2 and X4 − X5 both ≥ "positive but small" on E0 and on ER. On ER, X4 − X2 is rejected; on E0 both are inconclusive (the signal almost never occurs there).
- **Edge candidate: no.** Absolute net expectancy is negative for every exit, entry set and configuration.
- The agent-rally signal carries real information: it beats a random exit with the same holding-time distribution by ~10% of stake. But a plain short time stop (RC01's 15 s) beats it, because in agent coins the losses arrive faster or without a detectable rally first. With fees, slippage failures and unpayable quotes, every exit tested loses 4–32% of stake per trade.

## What changes
- RC04 closes: the opportunity is accessible in time (RC04-A) but does not beat the locked exit, and nothing tested is net positive.
- Under the BRIEF's scoped stop rule, the exit-skill family tested so far (RC01, RC04) has failed on development data at achievable delay; the selection family has not yet been tested on clean data.
- Most promising next direction: **BL1, avoid agent-dominated entries.** In RC04-B, ER positions in agent coins lose 14–32% of stake under every exit, against 4–11% for E0 entries in mostly normal coins. Not trading in agent-dominated conditions may be the largest controllable factor, and it needs no speed. It is a new hypothesis and needs its own pre-registration; this observation is not evidence for it (different entries and coins).

## Corrections after the first write-up (30 Nov)
- **D18:** the pool fee assumption (0.30%) was wrong; canonical PumpSwap SellEvents charge 0.43–1.25%. Re-run with 1.25%: all verdicts unchanged (ER X4 − X2 −0.016 rejected; X4 − X5 +0.049 meaningful; E0 inconclusive). The 0.30% run is preserved in `rc04/v1_poolfee030/`.
- The pre-registered shuffled-detection leakage null was **not run**. X5 is a related but not equivalent control. Recorded, not back-filled.
- Scope: this rejects the specified agent-rally exit within scope. It does not reject exit skill in general; RC01 remains inconclusive.
