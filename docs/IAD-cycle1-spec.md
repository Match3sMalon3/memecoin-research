# IAD cycle 1: inventory-adjusted demand (pre-registration, frozen before any outcome is computed)

Date: 30 Nov 2026, 22:50 CET.
Motivation: Marino et al. (fast early liquidity predicts graduation, but early participants later become sellers); Kamat (buyer counts inflate under coordinated cohorts, while independent SOL inflow barely moves); our RC02–RC05 (agent-made activity is not demand; abstention helps; nothing is net positive).
Question: **can a trader tell how much profitable opportunity remains, by weighing incoming independent demand against the inventory that early holders could liquidate?**
Scope: no new infrastructure, no APIs, no graduation targets.

## Data and status

* **Source:** 15 Oct 2026 curve trades (`upstream_r3/paths_r3.parquet`: wallet, side, SOL, post-trade reserves R1/R2/R3). The execution engine is `rc04/engine.py`, with the measured-latency configuration, stochastic failures, the real-SOL liquidity rule and the PumpSwap pool.
* **All 27,209 coins launched on 15 Oct,** so each coin's curve history is complete from launch.
* **Status:** this is **development data** (already inspected in RC01–RC06). No result here is evidence of a contemporary edge; prospective replication is required.

## Decisions

* **Selection:** one decision per coin, at a uniformly random canonical trade k with coin age in [120, 1800) s and before curve completion (seed 20261130 + 1).
* **Information:** trades up to and including k, in canonical order. Live receipt delay is modelled at execution, not in the features. This is a stated limitation, because information-mode data exists only for the recorder.
* **Execution:** buy 0.5 SOL using the engine's `enter()`. Exit using the engine's `liquidate()` at entry + h. Fees are 1.25% per side plus 0.001 SOL per attempt; failed or impossible sells follow the engine's rules. Terminal unsold positions are valued at 0.
* **Horizons:** **h = 300 s (primary)**; h = 900 s (single sensitivity).
* **Retained:** failed entries, inactive tokens and graduated tokens are all kept. Outcome rows include every status.
* **Chronological split:** decisions before 14:00 UTC train; decisions from 14:00 test, provided their decision time + h + 60 s is no later than 24:00.

## Inventory reconstruction (bounded, no invented holdings)

* **Method:** each trade's tokens = |ΔR2| between consecutive post-trade states (initial virtual reserve 1.073e9 tokens). Each wallet's inventory = curve buys − curve sells up to k.
* **Blind spot:** off-curve transfers are invisible.
* **Coverage diagnostics (reported):**
  * the share of wallets whose reconstructed balance goes negative (evidence of transfers in), and the token mass involved;
  * negative balances are clipped to 0 for features, with the clipped mass reported.

## Features (all as of trade k)

**Controls, in all models:** log coin age; log(1 + R3) for real SOL in the curve; log price relative to launch.

**M1, conventional pressure:**
* buy SOL and sell SOL, all wallets, over the last 60 s and 300 s;
* trade count over the last 60 s;
* price log-return over 60 s and 300 s.

**M2, independent demand** (controls + M2 only; M1's variables are not included):
* **Definitions:**
  * *agent* = the Mayhem vault;
  * *creator* = `is_dev`;
  * *early cohort* = wallets whose first buy in the coin landed within 2 slots of its first trade (sniper cohort, known by k);
  * *independent* = none of the above.
* **Features:**
  * independent buy SOL from **new** buyers (first buy in the coin inside the window) and from **repeat** buyers, over 60 s and 300 s;
  * number of distinct new independent buyers over 60 s and 300 s;
  * the agent's share of buy SOL over 60 s.

**M3, M2 plus inventory pressure:**
* the creator's remaining token share and the early cohort's remaining token share (each as a fraction of tokens sold from the curve);
* the top-10 holders' share and the Herfindahl index of holder inventories;
* **liquidation pressure ratio LPR** = constant-product payout if creator and early-cohort inventory were sold now, divided by current real SOL. A value above 1 means it cannot be absorbed;
* **in-profit overhang** = summed liquidation value of holders whose average cost is below the current price, divided by real SOL.

## Models and tests (no tuning)

* **Fitting:** every model is fit on train only. Features are winsorised at the train 1st and 99th percentiles and standardised on train.
* **Models:** OLS for net SOL; logistic regression for **downside** (net ≤ −0.125 SOL, i.e. −25% of stake).
* **Test metrics:**
  * Spearman IC between predicted and realised net;
  * AUC for downside;
  * economic magnitude = mean net of the top 20% of test decisions by predicted net, minus the test mean.
* **Comparisons:** M2 − M1 and **M3 − M2 (primary)**, with paired bootstrap 95% CIs over test decisions (one per coin), 2,000 resamples, seed 1.
* **Verdict on M3 − M2 (h = 300 s):**
  * **incremental information supported within scope** if (ΔIC CI above 0 and ΔIC ≥ 0.02) or (ΔAUC CI above 0 and ΔAUC ≥ 0.02);
  * **disproved within scope** if both CIs are below 0;
  * otherwise **inconclusive**.
  * The economic magnitude is reported in all cases. The 900 s horizon is reported without a separate verdict.
* **Strongest alternative explanation, checked as stated:** inventory variables may proxy coin stage, size or "creator about to dump" (the RC05 abstention mechanism). Controls address stage and size. The dump channel is examined by reporting M3 − M2 separately for decisions where the creator holds more than 0 versus exactly 0. This is descriptive, with no verdict.

## Amendment A1 (30 Nov 2026, 23:05 CET): registered after the outcome-blind coverage check, before any outcome

**Coverage finding:**
* Reconstructing wallet inventories from curve trades leaves 5.1% of wallets with negative balances. The negative mass equals **44% of positive inventory mass**, i.e. large off-curve redistribution (bundler-style buy, transfer, sell from many wallets).
* Wallet-attributed inventory (creator, early cohort, concentration) is therefore **not reliably reconstructible**. Clipping does not fix this, because transferred-out tokens also overstate the sender's balance.
* A separate ordering defect: trades were ordered by instruction index rather than execution sequence (`seq` disagrees for 13% of coins). Fixed by ordering on (slot, seq).

**Revised M3 primary (M2 + wallet-free inventory, exact from curve state and agent trades):**
* `outstanding` O = (1.073e9 − R2) − agent net tokens: tokens held off-curve by non-agent wallets, wherever they have been transferred.
* `lpr_all` = constant-product payout if O were sold now, divided by real SOL R3. A value above 1 means the overhang cannot be absorbed.
* `gain_ratio` = (O × current price) / (non-agent net SOL paid into the curve). A value above 1 means holders, in aggregate, sit on paper profit.
* `agent_inv_share` = agent net tokens / (O + agent net tokens).

**M3b (secondary, labelled "bounded, unreliable"):** M3 plus the wallet-attributed creator share, early-cohort share, top-10 share and HHI, all from clipped balances and capped at [0, 1]. M3b is reported but carries **no verdict**.

The verdict rule (M3 − M2 at 300 s) is unchanged. The dump-channel description splits on whether the creator's attributed balance is above 0 (bounded, as above).

## Note N1 (30 Nov 2026, 23:20 CET): a mathematical identity derived and verified before outcomes

**Algebra.** On a pure constant-product curve with virtual reserves (R1, R2), k = 30 × 1.073e9, and real SOL R3 = R1 − 30 (verified: k-ratio 1.000000 and R1 − 30 − R3 = 0 to 4 decimal places in 200,000 sampled rows), with outstanding tokens O = 1.073e9 − R2:
* the payout for selling O equals R1 − 30 = R3, so **`lpr_all` = 1**;
* (O × R1/R2) / R3 = **R1/30**, so `gain_ratio` is a pure function of price.

**Empirical check:** on coins without agent trades (R3 > 0.01; n = 5,633), `lpr_all` = 1 in 95% of decisions and corr(`gain_ratio`, R1/30) = 0.98. The residue comes from clipping and ordering.

**Consequence:**
* **Aggregate inventory pressure contains no information beyond the curve's price state.** The curve is the inventory ledger.
* Information about "inventory waiting to exit" can only come from the **distribution** of inventory across holders (who holds, at what cost, how likely to sell) or from agent distortion of the virtual reserves.
* The first of these is the part off-curve transfers make unreconstructible (A1).
* The registered M3 test is still run unchanged. Any increment it shows must come from agent-touched coins (32% of decisions). M3b (wallet-attributed, bounded) is reported without a verdict.

**Ordering:** (slot, seq) halves wrong-sign reserve steps relative to (slot, idx) (0.29% vs 0.62%), so seq is kept. Wallet-attribution coverage under seq order: 8.8% of wallets negative, negative mass 166% of positive. Under idx order: 5.1% and 44%. Either way, wallet-level inventory is unreliable.
