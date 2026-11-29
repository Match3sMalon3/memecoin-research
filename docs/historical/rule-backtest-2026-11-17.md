# Memecoin workflow: rule backtest (17 Nov 2026, corrected)

> Historical document, copied verbatim from the claude.ai project doc `claude/memecoin-rule-backtest.md` on 29 Nov 2026. See LEDGER D05 (re-audit flag).

## Question
Can entry and exit rules, run by a human or by an automated bot, make money after costs?

## Data and setup
- Every bonding-curve trade on 15 Oct 2026 (pumpdatafun sample): 27,209 tokens launched 00–20 UTC, 3.08M trades. Graduated tokens are included up to graduation.
- One entry per token when the entry rule fires. Fixed 0.5 SOL stake, filled against the curve's real reserves. The fill model matches real trades exactly (median ratio 1.0000 over 46,412 buys).
- Latency is counted in Solana blocks (about 0.4s each). Fills always happen strictly after the trigger trade: 0 = right behind it in the same block; 1, 2 or 4 blocks later.
- Costs: 0% or 1.25% per side, plus 0.001 SOL per transaction. Priority tips for winning block position are not modelled.
- 48 entry rules × 125 exit rules = 6,000 strategies per setting.
- Out-of-sample test: tune on even UTC hours, test on odd hours, so both halves cover every session. Per-session test: tune and test within Asia (00–07 UTC), Europe (07–13) or US (13–20).

## Correction to the first version
- The first version used whole-second timestamps for latency. At "0s" that let fills land before the trigger trade within the same second (look-ahead). Its "0.4s" was effectively 1–2s.
- It also split morning against afternoon, which confounded sessions.
- The +16.6% "0s" figure is void. Results below replace it.

## Results (top 20 rules tuned on even hours, median ROI on odd hours)
| Delay | No fees | 1.25%/side | Best session out of sample (1.25%) |
|---|---|---|---|
| Same block, right behind trigger | +7.9% | **+5.2%** | Europe +4.8%, US +4.2%, Asia +2.5% |
| 1 block (~0.4s) | −0.6% | −3.1% | US +1.2% (60% of top rules profitable) |
| 2 blocks (~0.8s) | −0.6% | −3.1% | none profitable |
| 4 blocks (~1.6s) | +0.2% | −2.3% | US +0.7% (75% of top rules profitable) |

- **Same block:** the best rule enters in the first 30s on 2+ SOL of buying (in the 10s before), skips tokens whose creator already sold, uses a 10% stop and 300% target, and exits after 15s. About 10,500 trades a day.
- **Sessions differ consistently.** The US session is the best for slower execution; Europe is the worst at every latency except same-block.
- **Same-block caveats:**
  - It is an upper bound. It ignores competing bots and the tips needed to win that block position.
  - It needs private order flow or validator-level access. As far as I know, Solana has no public mempool, so outsiders usually cannot place an order behind a trade in the same block.

## What loses least at human or terminal speed (all strategies)
- Avoid the first 30s after launch (unless you have same-block execution); 2–10 minutes is better.
- Tight stop-loss (5–10%), small take-profit (about 10%), short time stop (15–30s).
- Buy-flow and creator-sold filters make little difference.

## Interpretation
- Automation helps only at the extreme: same-block execution. That is MEV-searcher territory, an infrastructure arms race against established bots.
- At realistic outsider bot speed (next block or slower), almost nothing beats fees. There is a weak US-session pocket worth testing on more days.
- Persistent human winners made about +2.7% before fees on the same day. Their edge likely includes token selection (narrative, attention), which trade-flow rules don't capture.

## Next steps
1. Test the US-session pocket over several more days (needs more recent data, e.g. the pumpdata.fun archive).
2. Test the selection layer: whether token name, theme and early attention predict follow-on buying.
3. If same-block automation is considered: estimate tip costs and competition from existing searchers before any build.
