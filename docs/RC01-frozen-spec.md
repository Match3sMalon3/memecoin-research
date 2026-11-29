# RC01 — frozen specification (29 Nov 2026)

Frozen on the 15 Oct development data under BRIEF v1.1 section 6, **before any prospective (recorder) trading outcome was computed or inspected**. No recorder data has been opened for RC01. Changing anything below needs a written Ledger entry and voids the freeze.

## Universe
- SOL-quoted pump.fun bonding-curve tokens. Graduated tokens valued at their last curve state (flagged).
- Mayhem-agent trades (`BwWK17…de6s`) stay in the price path but are excluded from every demand measure.
- Pre-declared strata (secondary): agent-touched coins vs normal coins.

## Entry E0 (identical for all exits)
- First trade k with token age in [120, 600) s, **non-agent** buy SOL in (t−10 s, t] ≥ 2.0, that flow ≥ the flow in (t−20, t−10], and the creator/payer has not sold.
- Fill: first trade strictly after k in a block ≥ slot[k] + delay. Stake 0.5 SOL.

## Costs and valuation
- 1.25% per side; 0.001 SOL per transaction (2 per round trip). Failed-transaction cost not modelled (secondary, pending).
- V = executable value of selling the whole position: (R1 + s)·T / R2 on the recorded state, s = stake after fee, T = tokens received. Includes our own impact (assumption A1).

## Exits (maximum hold 600 s for all)
| | Delay 1 block | Delay 4 blocks |
|---|---|---|
| X1 fixed hold | sell at first state ≥ 600 s | same |
| X2 stop / take-profit / time | SL 15%, TP 300%, time 15 s | SL 15%, TP 10%, time 15 s |
| X3 sell absorption | Δ = 10 blocks, min drop 2%, exit if A < 0.5 | Δ = 2 blocks, min drop 2%, exit if A < 0.25 |

- A(Δ) = (V(m) − V(i)) / (V(i−1) − V(i)) for a qualifying sale i (any seller, V falls ≥ min drop); m = last state with slot ≤ slot_i + Δ; decision at block slot_i + Δ; fill ≥ that block + delay.
- Selection: maximum mean paired difference vs X1 on even launch hours (125 X2 and 12 X3 combinations, all recorded in `search_record_lat*.json`).

## Prospective test (not yet run)
- Data: recorder days that pass the completeness gate below, split chronologically 60/20/20; only the final 20% is the test.
- Proposed gate (Don to confirm, BRIEF change) before any day is used: `validate_blocks.py` completeness ≥ 99% on random slots and every reconnect window marked; days below the gate are reported, not silently dropped.
- Primary endpoint: paired difference X3 − X1 (and X2 − X1) in net SOL per entry, 95% CI by resampling days. Acceptance: lower bound > 0 on test days.
- Barriers 1–8 run and pass before results are read (P01 lesson). Leakage null: 100 time-shuffled runs including the selection step; the real result must exceed the null 95th percentile.
- Power (Q4): ~12 test days to detect +0.01 SOL/entry; ~2 test days for +0.025.

## Development results (15 Oct, odd hours; no verdict)
| | 1 block | 4 blocks |
|---|---|---|
| Entries (odd / all) | 339 / 700 | 338 / 697 |
| X1 net per entry | −0.028 | −0.034 |
| X2 − X1 | +0.010 (−0.029, +0.044) | +0.009 (−0.032, +0.046) |
| X3 − X1 | −0.001 (−0.042, +0.038) | +0.004 (−0.034, +0.042) |
| Null p95 for X3 − X1 (shuffled paths) | +0.063 | +0.067 |
| Random-entry baseline, X3 − X1 | −0.017 | −0.018 |

- Fragility: removing the top 5% of paired differences turns every X2/X3 advantage negative.
- All three exits lose money in net terms on these entries. Exit skill alone would be a partial result even if confirmed.
- Observation (not a finding): on shuffled paths active exits beat the fixed hold by about +0.05 to +0.07 SOL, far more than on real paths. Real price paths after a drop recover more often than random ordering would, so selling into drops is penalised.

## Amendments
### A1 — v1.1, 29 Nov 2026 (referee findings D09, item 2, item 4)
- Execution timing: every decision is a block D; execution in block D + delay at the state after the last recorded trade in or before that block. Entries use the same rule. Fixed hold and time stops convert seconds to blocks at 0.2163 s/block (measured).
- Execution status recorded: ok / graduated (A3, reported separately) / window (excluded).
- Because execution changed, the even-hour selection was re-run under v1.1 (no odd-hour or recorder data used). It changed:

| Delay | X2 v1.0 → v1.1 | X3 v1.0 → v1.1 |
|---|---|---|
| 1 block | SL 15% TP 300% 15 s → SL 5% TP 300% 30 s | Δ10 2% θ0.5 → Δ2 2% θ0.25 |
| 4 blocks | SL 15% TP 10% 15 s → SL 15% TP 300% 15 s | Δ2 2% θ0.25 → Δ5 2% θ0.25 |

- These v1.1 values are the frozen parameters for the prospective test (`rc01/results_v1.1/frozen_v1.1_lat*.json`).
- Sensitivity scenarios added (no selection, 4-block parameters): 10, 33, 51 blocks = measured receipt delay p50 workspace, p90 workspace, p50 Mac, plus an assumed 2 blocks to execute. Accessibility is not claimed from 1- or 4-block results.
- v1.0 code and results preserved (`rc01/v1_0/`, `rc01/results_v1.0/`, tag `rc01-v1.0`).
