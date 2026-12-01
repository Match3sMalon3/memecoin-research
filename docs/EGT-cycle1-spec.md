# EGT cycle 1 — Exploiting identifiable weak players (spec)

Protocol: CRP v1.0 (docs/CRP-v1.0.md, commit 1483ee4). Supplements BRIEF and LEDGER. Written and committed before the result was computed.

## Checkpoint (opening)

- **Master conjecture branch:** M-GT (game theory). The trenches are a negative-sum game whose surplus comes from systematically weak players. Positional seats (creator, speed, coordinated) capture most of it (RC06). Open question: is any part of that surplus available to a slow, non-manipulative seat, and under what observable conditions?
- **Why this is a new mechanism (§4 drift audit):** earlier cycles conditioned on price, flow, narrative or inventory states. This one conditions on the identity of the counterparty: who is on the other side of the trade. RC06-A found that losing persists strongly (period-1 losers lose −60% of volume in period 2; Spearman between periods 0.38, null p95 0.06), while winning among clean wallets does not. Weak players are identifiable in advance; strong ones are not. In poker terms: you can't copy the sharks, but you can see where the fish sit.
- **Proposition P2 (pre-registered):** for a slow seat entering at coin age 60 s and exiting at age 600 s, net of 1.25% fees each side, the return is higher in coins where period-1-identified losers supplied more of the buy SOL in the first 60 s.
  - Groups: G0 = loser share 0; G1 = positive share at or below the median of positive shares; G2 = above that median.
  - Success: mean net return in G2 > 0 with a 95% mint-bootstrap CI excluding 0, **and** G2 − G0 > 0 with its CI excluding 0.
  - Partial: G2 − G0 > 0 (CI excludes 0) while G2 ≤ 0. The condition helps, but not enough to cover costs.
  - Otherwise: P2 rejected for this formulation only (C04).
- **Assumptions:**
  - Loser labels come from launches before 10:00 UTC (period 1); P2 uses only launches from 10:00 UTC (period 2), so there is no label leakage.
  - Entry price = curve state after the last trade before age 60 s; exit price = state after the last trade at age ≤ 600 s.
  - Small stake, so own price impact is ignored.
  - A coin that graduates before 600 s is marked at its last curve state.
  - Latency is limited to the decision at 60 s; there is no queue modelling.
- **Data:** 15 Oct 2026 full trade paths (paths_r3, wallet level) and the RC06-A wallet groups. This is development data. HOLDOUT-1 is not touched.
- **Verification class (C08):** empirical, one day, descriptive-to-predictive. Not executable economic performance. A positive result needs replication on another day and then HOLDOUT-1.
- **Budget (C07):** about 1 CPU-hour, local files, no new downloads.
  - Expected information gain: whether counterparty identity is a usable condition for a slow seat. If it is, this opens a real-time-observable rule, since loser wallets are public and their buys show live.
  - Stopping condition: P2 computed once, as specified. No re-specification on the same day.
