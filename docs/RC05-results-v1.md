# RC05 results — abstaining by observable agent exposure (30 Nov 2026)

Spec: `docs/RC05-spec-v1.md` (pre-registered at b103917, no amendments). Runner committed with the even-hour check (e2b094d) before odd outcomes. Code and outputs: `rc05/run.py`, `summarize.py`, `rc05_odd.parquet`, `rc05_summary.json`. Engine = RC04-B corrected (D17, D18; 11/11 tests pass). Scope: 15 Oct, odd launch hours, one random decision time per coin at age 120–600 s, frozen RC01 exit (SL 15%, TP 300%, 15 s), 0.5 SOL stake. Development evidence on repeatedly examined data; prospective confirmation required.

## Candidates
6,431 odd-hour candidates; 33.1% had agent exposure by the decision time. Acceptance: P1 66.9%, P2 81.1%.

## Primary results (workspace delay distribution, liquidity fails, failures on)
| | P0 unfiltered | P1 abstain if exposed | P2 abstain if agent dominance ≥ 0.5 | No trading |
|---|---|---|---|---|
| Net per candidate | −0.0384 | −0.0117 | −0.0162 | 0 |
| Net per executed trade | −0.0390 (−0.042, −0.036) | **−0.0176** (−0.018, −0.017) | −0.0201 (−0.021, −0.019) | — |
| Trades / entries never filled | 6,332 / 99 | 4,282 / 21 | 5,185 / 31 | 0 |
| P(loss) | 95% | 96% | 96% | — |
| 10th percentile / worst 1% | −0.099 / −0.521 | −0.026 / −0.129 | −0.027 / −0.166 | — |
| Unsold at the end | 159 | 0 | 20 | — |
| Mean exit attempts | 1.57 | 1.02 | 1.11 | — |
| Capital utilisation | 2.3% | 1.7% | 2.0% | — |

Random abstention at the same acceptance share leaves the per-trade result at −0.039 (P0's), as expected; both policies are far beyond its 95th percentile.

## Verdicts
| Test | Result | Category |
|---|---|---|
| **H1** P1 − P0, net per trade | +0.0214 SOL (CI +0.019 to +0.024) | **meaningful improvement** (supported within scope) |
| **H2** within exposed candidates: dominance < 0.5 minus ≥ 0.5 | −0.032 vs −0.124: +0.092 (CI +0.079 to +0.105) | **meaningful improvement** (supported within scope) |
| P2 − P0 (secondary) | +0.0188 (+0.017, +0.021) | meaningful improvement |
| **Edge candidate** (any policy with net per trade CI > 0) | none: P1 −0.0176, P2 −0.0201 | **no**; within scope the best policy is **no trading** |

Same verdicts under the Mac delay distribution and without stochastic failures; under the hypothetical capped-liquidity bound H1 shrinks to +0.006 (positive but small) while H2 stays meaningful (+0.030), showing that much of H1's gain is avoiding positions that cannot be sold.

## Fragility (primary)
H1 shrinks from +0.021 to +0.019 with the top 1% of |net| removed and to **+0.006 with the top 5% removed**: most of its value is avoiding a minority of catastrophic positions (unsellable or collapsing). H2 stays large (+0.088 / +0.038). Leaving out each block of hours: H1 +0.020 to +0.024, H2 +0.085 to +0.101.

## What this means
- Visible agent exposure, and especially high recent agent dominance, identify worse entries before the decision. Avoiding them removes the catastrophic tail (P1: no unsold positions, worst 1% −0.13 instead of −0.52).
- It does not create a profitable policy. What remains loses ~3.5% of stake per trade, close to the cost floor (2.5% fees + two 0.001 SOL attempts ≈ 2.9%): in non-agent coins at these delays and this exit, the gross expectancy is about zero. **Abstention can remove losses; it cannot supply an edge.** A net-positive policy needs a source of positive gross expectancy that this study does not contain.
- Next: the positive part has to come from selecting winners (BL4: what persistent profitable traders' entry states look like), or from cheaper execution. Prospective confirmation of H1/H2 on recorder data is pending sufficient clean days.
