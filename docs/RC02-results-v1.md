# RC02 results — development data, 15 Oct 2026 (30 Nov 2026)

Spec: `docs/RC02-spec-v1.md` (pre-registered at f262462; amendment A1 at a9557e3 and A2 at 672ed6c, both before any outcome was computed). Code and outputs: `rc02/` (`build_events.py`, `analyze.py`, `diagnostics.py`, `balance_v1.json`, `balance.json`, `outcomes.json`, `diagnostics.json`). Data: Mayhem-agent coins (10,625), odd launch hours for every outcome. These are observed behaviours, not psychological claims (amendment 8).

## Comparability gate
- v1 matching: all 12 comparisons failed. The largest imbalance everywhere was the agent's own recent activity (SMD 0.48–0.65). Under v1 both predictions were inconclusive.
- A2 (added agent-activity and volatility tertiles to the cells): P1 passes at N = 10, 25, 100. **P2 fails at every N**: participant-caused rises come with far more concentrated buying (wallet Herfindahl SMD 0.57–0.64), fewer participant trades and stronger prior trend. They are structurally different events, so the matched comparison cannot be made.

## Verdicts
| Prediction | Verdict (scope: 15 Oct, agent coins, odd hours) | Evidence |
|---|---|---|
| **P1** participants buy more after agent-caused rises | **Supported within scope** | Participant buy SOL in the next 25 blocks: 0.089 after agent rises vs 0.011 in matched no-move windows, difference +0.077 SOL per event (coin-bootstrap 95% CI +0.068 to +0.088; 0 of 2,000 permutations as large; Holm-adjusted p ≤ 0.001). Same direction at N = 10 (+0.023, 5.4×) and N = 100 (+0.299, 17.7×). 13,857 agent rises vs 6,696 controls at N = 25. |
| **P2** buyers after agent rises see worse price paths than buyers after participant rises | **Inconclusive (groups not comparable)** | Gate failed at every N after A2; no outcome used. Per A2, no further matching changes in RC02. |

## Fragility (P1, N = 25)
All events +0.077 · top 3 removed +0.072 · top 1% of treated removed +0.055 · top 5% removed +0.028 · leaving out each block of hours +0.070 to +0.084. The effect stays positive and far above the equivalence bound (+0.001), but a large part of its size comes from a heavy tail of big responses.

## Diagnostics (no verdict)
- **Agent decision rule (amendment 1).** Whether the agent trades in a given block is weakly predictable from what is visible before it: AUC 0.574 on odd hours (shuffled labels 0.500), trained on even hours, 490,560 test blocks. It trades more when recent volatility is higher, the curve is further along and the price has just risen. Its trading is therefore not an independent random intervention, which is why recent agent activity and volatility were matched in A2.
- **Is it the agent's capital or the price move?** Controlling for the nine covariates and launch hour, each SOL the agent spends in the event window is followed by +0.008 SOL of participant buying (95% CI −0.002 to +0.022): no detectable effect of the agent's money itself. In P1, participants respond to the price move, which the agent produces at about 11× its capital.
- **Symmetry (amendment 2).** After participant-caused falls, participants net-sold 0.010 SOL less than after participant-caused rises (N = 25, CI −0.016 to −0.004; more selling follows rises). After agent-caused falls, participant net selling was +0.046 SOL above controls at N = 100 (CI +0.025 to +0.082), but not beyond the null's 95th percentile (p = 0.059). Agent-fall comparisons at N = 10 and 25, and participant fall-vs-rise at N = 100, failed the gate.
- Mixed-cause windows excluded: 17,798 at N = 25 (all hours).

## What this does and does not show
- Shown: participant buying rises sharply after price rises that the protocol's own agent produced, compared with quiet moments in comparable coins. The response tracks the visible price move, not the agent's spending.
- Not shown: that these buyers lose money (P2 untested), that they are deceived, or any trading advantage. A response to visible momentum is expected of momentum traders and bots too.

## Proposed next step (not run; needs approval)
P2 can be asked against a comparable benchmark: the subsequent price path of participant buys after agent rises vs participant buys in the matched no-move windows that already pass the gate (P1's design). It answers whether buying after protocol-made rises is worse than buying at quiet moments in the same kind of coin. It would be a new, separately pre-registered comparison, and it reports price paths only until D15 is resolved.
