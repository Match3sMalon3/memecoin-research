# RC02 proposal — protocol-generated price movement vs participant demand (Mayhem)

**Status: proposed 29 Nov 2026, not authorised to run.** Needs Don's go-ahead (BRIEF rule 1: one cycle at a time; RC01 stays frozen and incomplete). No data has been analysed for RC02. Written before any RC02 result exists.

## Why this cycle
On 15 Oct the Mayhem agent (`BwWK17…`, pump.fun's house trading agent) made 24% of curve trades and touched 39% of coins. Each agent trade moves the virtual SOL reserve about 10.8× the SOL it pays, pays no fee, and its buys and sells are near-balanced. So in agent coins a large part of every price chart is protocol-generated, not demand. That is a concrete mechanism behind "the last one holding the bag", and it can be measured exactly, because every trade's price impact can be attributed to its sender.

## Mechanism (falsifiable)
**M:** participants treat agent-generated price rises as demand and buy into them; because the agent's flow is balanced and carries no information about later participant demand, participants who buy after agent-generated rises are left holding the bag more often than participants who buy after participant-generated rises of the same size.

M makes two predictions; it is disproved within scope if both fail.
- **P1 — participants respond to agent moves.** After an agent-generated rise (log-price change ≥ x within W blocks, made entirely by agent trades), participant buy SOL in the next N blocks exceeds that after matched windows without a rise (same coin age bucket, same pre-window participant flow).
- **P2 — those buyers do worse.** Participant buys made within N blocks after an agent-generated rise have a lower round-trip outcome than participant buys within N blocks after a participant-generated rise of the same size, matched on coin age, curve progress and pre-window flow.

## Measurement
- Attribution: each trade's Δlog(price) from consecutive recorded states, assigned to its sender class (agent / participant). Exact on the dev data (constant product holds for participant trades; agent trades measured as recorded).
- Outcome for a participant buy (P2): the mark-to-market of that buy's tokens, sold into the curve at a fixed horizon H after the buy, fees included. Same valuation code as RC01 v1.1 (end-of-block state; graduated outcomes reported separately, D15 bound applied).
- Primary endpoint: difference in mean outcome per SOL (P2), agent-preceded minus participant-preceded, 95% CI by resampling coins.
- Pre-set values: x = 10%, W = 10 blocks, N = 25 blocks, H = 600 s. At most 2 variants: N = 10 and N = 100. No other tuning.
- Null: permute the cause label (agent / participant) of the preceding rise within matched strata, 1,000 times; the real difference must lie beyond the 95th percentile.

## Data and scope
- Development and first test: 15 Oct 2026, agent-touched coins only (10,625 coins). Even/odd launch hours split as in RC01.
- Confirmation: prospective recorder days that pass the completeness gate, canonical replay mode (D12), agent identified by its address.
- Out of scope: any trading policy. If M holds, a policy test (for example, not buying after agent-generated rises, or exiting when the agent starts selling) is a separate cycle.

## Barriers (BRIEF section 4, adapted)
Temporal integrity (attribution uses only trades up to the window end); zero-move check of the outcome valuation; leakage null as above; random-timing baseline (participant buys at random times in the same coins); fragility (top 1/5% removed, leave-one-block-of-hours-out); universe listed; every variant recorded.

## Budget and stop rule
One dataset, one mechanism, 2 variants, no paid data. If P1 and P2 both fail on the dev data's odd hours, M is recorded as disproved within scope and not retried without a new reason.
