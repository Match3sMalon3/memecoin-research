# RC06-A results — expert validation (30 Nov 2026)

Spec: `docs/RC06A-spec-v1.md` (7900064), amendment A1 (4606ace), both before outcomes. Code: `rc06/build_positions.sql`, `analyze_a.py`; outputs `positions.parquet`, `rc06a_wallets.parquet`, `rc06a_results.json`. Scope: 15 Oct only; period 1 = coins launched 00–10 UTC, period 2 = 10–20 UTC; realistic accounting (1.25% protocol fee per side, actual network fees and tips, failed-attempt costs, end-of-day inventory at executable value). Development data; one day.

## Population
1,714,610 wallet–coin pairs. 1,375 wallets eligible (≥ 20 positions in period 1, ≥ 10 in period 2, ≥ 1 SOL each, ≤ 20% incomplete inventory). Flags among eligible: 466 coordinated (co-buy linkage), 122 speed-advantaged, 90 creators; 758 clean. Period-1 groups: 219 winners (top quintile, still profitable without their best position), 56 top-quintile wallets failing the lucky-trade test, 825 ordinary, 275 losers.

## Results (period 2)
| Group | Clean wallets | Aggregate ROV | Mean ROV | Profitable | All eligible: aggregate ROV |
|---|---|---|---|---|---|
| Winners | 113 | **−0.7%** | −1.6% | 42% | +1.8% |
| Ordinary | 467 | −0.6% | −3.6% | 32% | −0.1% |
| Losers | 178 | −59.7% | −22.7% | 10% | −53.3% |
| Top quintile, lucky (failed best-trade test) | 34 | −53.2% | −13.1% | 24% | −28.8% |

## Gate (clean winners)
- (a) Aggregate period-2 ROV −0.74%, wallet-bootstrap 95% CI **−2.4% to +0.6%** → lo ≤ 0.
- (b) Mean ROV winners − ordinary +2.0 pp, CI **−0.1 to +4.1 pp** → lo ≤ 0.
- **Gate not passed.** Verdict: **persistent net-profitable skill not shown** within scope (one day, morning → afternoon, clean wallets). Per the spec, RC06-B is not started and BL4 pauses until multi-day recorder data exist.

## Secondary findings
- **Rank persistence is strong**: Spearman ρ of period-1 and period-2 ROV 0.38 (clean) against a permutation 95th percentile of 0.06. Much of it is persistent *losing*: losers − ordinary −19 pp (CI −24 to −15 pp). Bad trading is far more persistent than good trading.
- **With the excluded wallets included, winners are net profitable** (+1.8%, CI +0.5% to +3.0%; winner − ordinary +3.2 pp, CI +1.5 to +4.9). Post hoc (not pre-registered, overlapping flags): coordinated winners +3.0% aggregate, speed-advantaged winners +4.4%, creator-linked +1.3%, clean winners −0.7%. **The persistent profits found sit with wallet rings, launch-block speed and creators** — advantages a newcomer cannot use (consistent with L03).
- The lucky-trade test matters: 56 top-quintile wallets whose profit depended on one position lost heavily in period 2.

## Limitations
Funding relationships were not traced (side wallets funded through exchanges remain hidden). One day only, so this is morning → afternoon persistence. Co-buy linkage, speed and creator flags are pre-set and coarse. End-of-day inventory is valued at executable prices, not at the eventual exit.

## What it means
On 15 Oct, after realistic costs, no group of clean, independent traders made money persistently; the persistent profits belonged to coordinated wallets, launch-block speed and creators. The search for a transferable source of positive returns has not found one in single-day data. The next test of BL4 needs multiple days of complete recorder data (wallet histories across days), so it waits for the recorder data to pass the 99% completeness gate.
