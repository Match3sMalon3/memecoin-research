# RC04-A results — accessibility of selling into agent-caused rises (30 Nov 2026)

Spec: `docs/RC04A-spec-v1.md` (pre-registered fb43a92; amendment A1 a9d9fe5, before measurement). Code: `rc04/` (`verify_extremes.py`, `verify_sells.py`, `accessibility.py`, `summarize.py`); outputs `accessibility_summary.json`, `accessibility_rows.parquet`, `decay_curve_median.npy`. Scope: 34,072 agent-caused rises in 7,948 coins, 15 Oct, all hours. **All October delay scenarios are hypothetical sensitivities** (no receipt timestamps for that day). Development data; prospective replication required.

## Adversarial verification (requirement 5): passed
On RC03's four most extreme paths, canonical blocks match the dataset exactly in events, order, side and reserves; participant buy and sell quotes match constant product to within 1e-7; agent trades move virtual SOL 18–366× the SOL paid. New: in Mayhem curves virtual SOL can exceed real SOL by hundreds of SOL. **34% of peak-moment quotes for a 0.5 SOL position exceed what the curve could actually pay** (real SOL + the position's own SOL). Both liquidity bounds (capped / fails) are therefore reported.

## Provenance (by-product)
Upstream `pumpdatafun/pump-fun-trades-sample` changed on 30 Nov (05:42 UTC). At revision d4ff21c its landed rows equal our preserved copy exactly on all 12 shared columns (21,801,882 rows, both directions of EXCEPT ALL = 0). Real SOL reserves (R3), `seq`, fees, pool columns and failed rows were read at that pinned revision into a separate file.

## The opportunity and how fast it decays (holder who bought 0.5 SOL just before the rise; full-position liquidation value)
- At the end of the rise, the median holder is up +19% of stake (capped bound). The median gain decays to +18% after 3 blocks (~0.65 s), +16% after 10 blocks, +12% after 25, +5% after 60 and 0 by 150 blocks (~32 s).
- Already reversed below the pre-rise value when our information arrives: 0% at 0 s, 5% at 0.5 s, 13% at 1.6 s, 26% at 5 s, 39% at 13.2 s, 48% at 30 s; 16% (workspace delay distribution) and 20% (Mac quantile distribution).

## Selling at execution vs holding 600 s (A, per unit of stake; coin-bootstrap 95% CI)
| Scenario (information delay + execution) | Reversed by execution | A, capped & last mark | A, fails & total-loss bound | Coins with mean A > 0 |
|---|---|---|---|---|
| 0 s + 2 blocks (hypothetical) | 2.7% | +0.62 (0.57, 0.66) | +0.60 (0.57, 0.62) | 98% |
| 1.6 s + 2 blocks (decision scenario) | 15.9% | **+0.59 (0.54, 0.63)** | **+0.56 (0.54, 0.58)** | 95% |
| measured workspace distribution + 2 | 18.5% | +0.58 (0.52, 0.61) | +0.54 (0.52, 0.56) | 94% |
| Mac quantile distribution + 2 (approx.) | 22.0% | +0.56 (0.50, 0.59) | +0.52 (0.49, 0.54) | 91% |
| 13.2 s + 2 blocks | 39.1% | +0.46 (0.41, 0.50) | +0.41 (0.39, 0.43) | 81% |
| 30 s + 2 blocks | 48.4% | +0.35 (0.30, 0.39) | +0.30 (0.28, 0.32) | 69% |

All four bound combinations and both execution delays are in `accessibility_summary.json`; even and odd hours agree.

## Verdict (pre-registered rule)
**Plausibly accessible:** at 1.6 s + 2 blocks the CI lower bound of mean A is far above +0.025 under both D15 bounds and both liquidity bounds. RC04-B proceeds.

## Caveat that RC04-B must resolve
A compares selling with **holding for 600 s**. Most of A is avoiding the agent's later collapse (RC03: −72% relative), not catching the top of the rise: the rise itself is worth a median +19%, and A stays large even at 30 s. Selling at almost any time in these coins may beat holding. RC04-A therefore shows the information arrives in time, not that the agent-rally exit is a good exit. That is RC04-B's job: the same entries exited by RC01's locked rules, which also cut losses, and by a random-time exit.
