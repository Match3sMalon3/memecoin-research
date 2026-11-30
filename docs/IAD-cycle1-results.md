# IAD cycle 1: results (inventory-adjusted demand)

Pre-registration: `docs/IAD-cycle1-spec.md`. The spec (c2f0693), amendment A1 (e803ae1) and note N1 (8298879) were all pushed before any outcome was computed.
Data: 15 Oct 2026 **development data**. 14,309 coins with one decision each; train before 14:00 UTC (8,298), test from 14:00 (6,011).
Execution: `rc04/engine.py` (measured latency, stochastic failures, real-SOL liquidity rule, PumpSwap). Every status is kept: curve 5,698; terminal unsold 156; pool 84; no entry 73 (at h = 300 s).

## 1. A structural result, derived before outcomes (note N1)

On a pure constant-product bonding curve, **aggregate holder inventory is fully determined by the curve's price state**:
* selling all outstanding tokens returns exactly the real SOL in the curve (liquidation-pressure ratio = 1);
* holders' aggregate paper gain equals R1/30, a function of price alone.

This is verified on the data: the k-ratio is 1.000000, `lpr_all` = 1 in 95% of decisions on coins the agent never touched, and corr(gain, R1/30) = 0.98.

**"How much inventory is waiting to exit" therefore carries no information beyond the price state, in aggregate.** Any extra information must come from:
* the **distribution** of inventory across holders (who holds it, at what cost, how likely they are to sell); or
* agent distortion of virtual reserves (32% of decisions).

**Coverage finding (A1):** wallet-level distribution is **not reconstructible from curve trades**. Off-curve token transfers equal 44–166% of positive inventory mass, depending on within-slot ordering; 5–9% of wallets sell tokens they never bought on the curve. This is the bundler pattern: buy, distribute, sell from many wallets. Holdings were bounded, not invented.

## 2. Pre-registered comparison

| h = 300 s (primary) | Spearman IC (net) | AUC (downside ≤ −25%) | Top 20% minus mean (SOL per 0.5 SOL) |
|---|---|---|---|
| M1, conventional pressure | 0.397 | 0.857 | +0.042 |
| M2, independent demand | 0.513 | 0.920 | +0.049 |
| M3, + wallet-free inventory | 0.525 | 0.924 | +0.049 |
| M3b, + wallet-attributed (bounded, no verdict) | 0.509 | 0.929 | +0.049 |

* **M2 − M1:** ΔIC +0.117 (CI +0.099 to +0.133); ΔAUC +0.063 (+0.051, +0.075). **Independent-demand measures carry more information than raw flow.** This is consistent with Kamat and RC02.
* **M3 − M2 (primary):** ΔIC +0.012 (CI +0.007 to +0.017); ΔAUC +0.004 (+0.002, +0.006); top-20 difference +0.0004 (CI includes 0). The CIs are above 0, but below the pre-registered meaningful threshold of 0.02. **Verdict: inconclusive.**
* **h = 900 s (sensitivity, no separate verdict):** M3 − M2 ΔIC +0.021 (CI +0.015 to +0.026). This formally clears the threshold.
* **Test set:** mean net −0.065 SOL per 0.5 SOL at 300 s and −0.072 at 900 s. Downside rate 16% and 18%.

## 3. What the models actually learn (post hoc, labelled)

* **Quiet coins dominate the ranking.** 58% of test decisions are on coins with fewer than 3 trades in the last minute. There the net is almost exactly round-trip fees (−0.021, sd 0.04). Active coins average −0.125 (sd 0.17). The high ICs and AUCs come largely from **ranking quiet coins (small, certain loss) above active ones (large, uncertain loss)**.
* **Top-ranked trades still lose:** the top 20% of every model has a **negative** mean net (M3: −0.016 SOL, about −3%, roughly the fees). Only **0.2%** of those trades are positive. The top 5% is no better.
* **Within active coins only,** M3 adds nothing over M2: IC 0.437 vs 0.440 (300 s) and 0.459 vs 0.459 (900 s). The 900 s pass comes from separating quiet coins, not from inventory.

## 4. Answers to the cycle's questions

* **Incremental information gain of inventory pressure:** small, statistically detectable, below the meaningful threshold at the primary horizon, and absent among active coins.
* **Economic magnitude:** none usable. No model finds a positive-expectancy subset. The best that any of them achieves is to lose only the fees. This replicates RC05: within this scope, the best policy is not to trade.
* **Strongest alternative explanation:** the models rank **activity and volatility** (quiet coins lose only fees), not remaining opportunity.
* **Does the mechanism warrant further investigation?**
  * **Aggregate form: no.** By the curve identity it is redundant with price.
  * **Distributional form: possibly, but only with token-transfer data.** That means SPL token transfers between wallets, so inventory can be followed off the curve. That is a data-acquisition step, so it is registered as backlog **BL5** and not started. The independent-demand finding (M2 over M1) is the robust part and feeds the next selection work.

## 5. Defect noted

* **D23:** earlier cycles ordered trades within a slot by instruction index; execution sequence (`seq`) is more accurate (wrong-sign reserve steps 0.62% → 0.29%). This affects within-slot ordering only.
* RC01–RC06 used index order through the engine arrays. A small re-audit flag is set on fills within multi-trade slots. No verdict changes are expected, but this is not verified.
