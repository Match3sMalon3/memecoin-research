# RC03 results — development data, 15 Oct 2026 (30 Nov 2026)

Spec: `docs/RC03-spec-v1.md`, pre-registered at 64beb17, no amendments. Code and outputs: `rc03/` (`build.py`, `analyze.py`, `results.json`, `analyze_out.txt`, `posthoc_attribution.py/.json`). Scope: Mayhem-agent coins, odd launch hours, RC02's N = 25 events and A2 matching cells, horizon 600 s. Price paths only; not executable proceeds (D15). Data already examined in RC01/RC02: **prospective replication is required**.

## Path status (all kept, requirement 6)
Agent rises: 17,724 ok, 897 graduated (4.8%), 32 inactive. Controls: 5,525 ok, 2,096 inactive (27%, price unchanged), 41 graduated, 6 censored (excluded, horizon after data end). Buys (buyer level): agent rises 14,341 ok + 1,346 graduated; controls 1,319 ok, 5 inactive, 4 graduated, 4 censored.

## Verdicts
| Level | Verdict | Evidence |
|---|---|---|
| **E — event level (primary)** | **Supported within scope, economically meaningful** | 600 s log return after agent rises −1.687 vs −0.414 after matched quiet moments: **D = −1.27** (coin-bootstrap 95% CI −1.37 to −1.17; 0 of 2,000 within-cell permutations as low; meaningful threshold −0.025). Excluding graduated paths (sensitivity): −1.29. Fragility: −0.94 (top 5% of |R| removed) to −1.45 (leaving out hours 15–19). |
| **B — buyer level** | **Inconclusive (buyer groups not comparable)** | Buyer gate failed: buyers after agent rises are less often repeat buyers of the coin (SMD −0.28) and have more earlier trades that day (+0.33). Descriptive only, no verdict: −1.59 (CI −1.86 to −1.25). |

A log return of −1.27 means the price ten minutes later is about 72% lower relative to the matched comparison.

## Downside diagnostics, event level (agent rise vs control, ATT weights)
| | Agent rise | Control | Difference (95% CI) |
|---|---|---|---|
| P(loss at 600 s) | 74.5% | 59.1% | +15.4 pp (+13.1, +18.4) |
| Mean maximum adverse excursion (log) | −2.20 | −0.57 | −1.62 (−1.71, −1.53) |
| 10th percentile of return (log) | −5.27 | −1.76 | −3.50 (−3.85, −3.10) |
| P(back to entry price, given it went below) | 67.1% | 40.7% | +26.3 pp (+23.1, +28.8) |

Agent-rise paths are both worse and far more volatile: they fall further, and more often come back above the entry price at some moment before ending lower.

## Post-hoc attribution (not pre-registered, no verdict)
Splitting each 600 s path into the part produced by agent trades and by participant trades: after agent rises the agent's own later trades account for −1.82 (controls −0.44) and participants' trades for +0.13 (controls +0.02). **The fall is made by the agent, not by participants selling.** One traced coin: the agent pushed the curve's virtual SOL reserve from 15 to 30 SOL and later down to 0.04 SOL within ten minutes; participants' trades on that curve still follow constant product exactly, so these are the prices they trade at.

## Interpretation (behaviour and mechanics only)
- On 15 Oct, a rise produced by the Mayhem agent was on average followed within ten minutes by a much larger fall produced by the agent itself. Combined with RC02 P1 (participants buy ~8× more after such rises), participants were buying into moves the protocol later reversed. Whether they misread them, trade them knowingly, or are bots is not established.
- Consistent with a balanced agent whose trades move the price ~11× their capital in both directions: its rises are temporary by construction.
- Not shown: executable losses for real positions (D15; sale proceeds at those prices are not computed here), any profitable strategy, or that fading is possible (the curve has no short side).

## Proposed next cycle (requirement 10; not run, needs approval)
**RC04 — exit policy: sell into agent-caused rises.** On a bonding curve the only way to use this is to *exit*: a holder who sells while the agent has inflated the price, instead of holding through the agent's reversal. Test, on identical entries (RC01 E0 and random holders): exit when an agent-caused rise is detected vs RC01's frozen exits.
- Signals in information mode with measured receipt delays (Mac p50 1.6 s, p90 13.2 s ≈ 8 and 62 blocks) plus an assumed send-and-land time; fills in canonical mode at the execution block.
- Fees 1.25% per side + 0.001 SOL per transaction; failed-transaction sensitivity; D15 PumpSwap liquidation for graduated positions, or the bounded treatment if still open.
- Pre-registered horizons, one detection rule (RC02's: ≥10% in 10 blocks, ≥90% agent-attributed), no tuning on outcomes; prospective test on recorder data.
- The key unknown: agent reversals can come within a few blocks (the traced coin reversed in ~3 blocks), so the advantage may exist only at speeds we cannot reach. That would be the verdict "not accessible to us".
