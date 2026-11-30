# RC06-A — pre-registered specification v1 (30 Nov 2026): are the apparent experts persistently profitable?

Approved by Don 30 Nov 2026 as the first part of RC06 (BL4). Committed before any RC06-A statistic. RC06-B (skill decomposition) and RC06-C (decision principles) proceed only if this gate passes. RC05 is preserved untouched.

## Data and scope
- 15 Oct 2026, the only complete dataset: all landed bonding-curve trades (`paths_r3`, with actual network fee and tip per trade) plus each graduated coin's migration-pool trades and all failed curve attempts (upstream revision d4ff21c).
- **Period 1:** coins launched 00:00–09:59 UTC. **Period 2:** coins launched 10:00–19:59 UTC. Coins and positions are disjoint; positions are followed to the end of the data (24:00).
- Revisiting L01–L04 (requirement 1): L01–L03 rest on the Jun–Jul corpus with missing buys and partial coverage; it cannot support corrected accounting, so those entries stay as recorded and are not re-run. RC06-A replaces L04 with corrected definitions and accounting. Single day: persistence is morning→afternoon only; multi-day replication needs recorder data.

## Participants and positions
- Participant = every wallet except the Mayhem agent vault. Position = one wallet in one coin.
- **Net SOL of a position:** sells received (curve: SOL × (1 − 1.25%); pool: gross × (1 − 1.25%)) − buys paid (SOL × (1 + 1.25%)) − actual network fees and tips of its landed trades − fees and tips of its failed attempts on that coin + executable value of tokens still held at 24:00 (curve: sale into the last state, limited to the curve's real SOL, minus 1.25%; graduated: sale into the last pool state minus 1.25%). Fee rate 1.25% on both venues is assumption A8 (canonical checks: curve 1.25%, pool 0.43–1.25%).
- **Volume** = SOL spent on buys. **ROV** = net / volume.

## Exclusions and flags (requirement 3), all fixed now
- *Incomplete inventory:* a position that sells more than 101% of the tokens it bought (tokens arrived from outside). A wallet with > 20% such positions in either period is excluded from classification; flagged positions are excluded everywhere.
- *Creator involvement:* positions where the wallet is the coin's creator or payer are excluded; a wallet that created or paid for any coin that day is flagged `creator` and excluded from the clean set.
- *Coordinated wallets:* two wallets are linked if both bought the same coin within 10 slots of each other in ≥ 5 coins that make up ≥ 50% of the smaller wallet's coins (day-wide). Connected linked wallets form a cluster. Cluster members are excluded from the clean set; a robustness run classifies clusters as single units.
- *Inaccessible execution:* a wallet with ≥ 50% of its entries in the coin's launch block or within 2 s of launch is flagged `speed` and excluded from the clean set.
- *Funding relationships:* not traced (no free bulk source within budget for 15 Oct). Recorded as a limitation; exchange-funded or side wallets remain undetected.
- *Lucky trades:* a wallet counts as a period-1 winner only if its period-1 ROV stays > 0 after removing its single best position.

## Eligibility and groups
- Eligible: ≥ 20 positions and ≥ 1 SOL volume in period 1, and ≥ 10 positions and ≥ 1 SOL in period 2.
- Period-1 groups among eligible wallets (by period-1 ROV): **winners** = top quintile with the lucky-trade condition met; **losers** = bottom quintile; **ordinary** = the middle three quintiles. Everyone eligible is analysed; nobody is selected on period 2.

## Tests (period 2 only for outcomes)
- **Primary (gate):** clean winners (not creator, not speed, not in a cluster, complete inventory):
  (a) aggregate period-2 ROV (sum net / sum volume) with wallet-bootstrap 95% CI (2,000), and
  (b) mean period-2 ROV of clean winners − ordinary, wallet-bootstrap CI.
  **Gate passes** if (a) lo > 0 and (b) lo > 0.
- Secondary: Spearman correlation of period-1 and period-2 ROV among all eligible and among clean wallets, against a null from 2,000 permutations of period-2 values; share profitable in period 2 by group; same for losers vs ordinary; cluster-as-unit robustness; groups with speed and creator wallets included.
- Reported for every group: wallets, positions, volume, net SOL, ROV, share profitable, and a cost breakdown (protocol fees, network fees and tips, failed-attempt costs, end-of-day inventory value).

## Verdicts
- Gate passed → "persistent net-profitable skill supported within scope (one day)"; RC06-B is proposed.
- (a) lo ≤ 0 but (b) lo > 0 → "relative skill only": better than ordinary but not net profitable; RC06-B not started; recorded.
- Otherwise → "persistent net-profitable skill not shown"; BL4 paused until multi-day recorder data exist.

## Amendments
### A1 — 30 Nov 2026, implementation clarifications before any outcome
- A *position* for counting eligibility is a wallet–coin pair with at least one landed buy. Wallet–coin pairs with only failed attempts are not positions, but their attempt costs are charged to the wallet's net and volume-free cost in that period. Pairs with sells but no landed buys are incomplete-inventory positions.
- Co-buy linkage is computed for eligible wallets against all wallets (first landed curve buy per coin, within 10 slots).
- Pool end-of-day value uses the reserves before the last recorded pool trade (the closest stored state).
