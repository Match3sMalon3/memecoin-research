# GT-07A — independent check by Claude (Issue #2, item 3)

1 Dec 2026, CRP v1.0 + ECP v1.0. Code: `gt/gt07a_check.py` is written independently from the spec and does **not** import `gt/gt07a.py`. Output: `gt/gt07a_check.json`; 0.08 CPU s of 60.

ChatGPT's earlier printed output is preserved verbatim as `gt/evidence/gt07a_chatgpt_output_20261201.txt` (sha256 6889c484…, produced at 10:15 today). It was compared without re-executing `gt07a.py`.

## Independent derivation

A position with RQ/k = x/600 sold at virtual reserve x yields **P(x) = r·x²/(600 + x)** and leaves **y(x) = 600x/(600 + x)**. Exact entries, linear in p:

| Quantity | Value |
|---|---|
| First seller now: P(60) | 237/44 |
| Second seller now: P(600/11) | 395/88 |
| Wait while the other sold now: E[P(600/11 + d)] | 22799005/5569904 · p + 189679/62392 |
| First to sell after both wait: E[P(60 + d)] | 2765/624 · p + 395/104 |
| Second to sell after both wait: E[P(y(60 + d))] | 1817/546 · p + 1185/364 |

**Feasibility:**
- Every sale state stays within reserve 30 to 115.005.
- Joint inventory holds: 2Q ≤ k/30 − k/60.

## Agreement with ChatGPT

- All four indifference roots match exactly in both variants:
  - fair: 1471527/3174545 and 58/121;
  - priority: 1819646/3174545, 138/385, 102128/288595 and 162/253.
- The example matrices and mixed probabilities match: fair at p = 0.47, wait probability 0.42194 each; priority at p = 1/2, wait probabilities 0.56157 for F and 0.32326 for the other player.
- **The matrix and the equilibrium claims at the grid points are reproduced.**

## Findings beyond the reproduction

**F1. The 1/100 grid missed an equilibrium region in the priority variant.**
- For p ∈ (102128/288595, 138/385) ≈ (0.35388, 0.35844), the **unique pure equilibrium is (F sells, other waits)**.
- No grid point falls in that interval. ChatGPT's grid summary jumps from (sell, sell) at j ≤ 35 to no pure equilibrium at j ≥ 36.
- Complete exact region map for the priority variant:

| Interval of p | Equilibrium |
|---|---|
| [0, 0.35388) | (sell, sell) |
| (0.35388, 0.35844) | **(sell, wait)** |
| (0.35844, 0.57320) | No pure NE; unique fully mixed NE |
| (0.57320, 0.64032) | (wait, sell) |
| (0.64032, 1] | (wait, wait) |

**F2. Weak multiplicity at the crossings.** At p = 1471527/3174545 (fair) the pure equilibria are (sell, sell), (sell, wait) and (wait, sell). At p = 58/121 they are (sell, wait), (wait, sell) and (wait, wait). The same happens at the priority crossings. Region labels apply to open intervals only.

**F3. Fair-game mixed equilibrium.** On the open interval (0.46354, 0.47934) there are two asymmetric pure equilibria plus one symmetric mixed equilibrium (wait probability 0.5134 at the interval midpoint). No fully mixed equilibrium exists outside that interval.

**F4. Preemption overturns individual optimal stopping.**
- A lone holder waits iff p > **138/385 ≈ 0.35844**.
- In the fair game, for p ∈ (138/385, 1471527/3174545) the **unique** equilibrium is (sell, sell). Both holders sell even though each would wait alone.

**F5. A preemption dilemma.**
- In the fair game, (wait, wait) gives each holder more than the unique equilibrium (sell, sell) whenever p > **4/11** (exact).
- So for p ∈ (4/11, 1471527/3174545) ≈ (0.3636, 0.4635) the unique equilibrium is Pareto-dominated. Each holder loses 0.141 per position at p = 2/5 and 0.335 at p = 9/20, with positions worth about 5.
- This is the exit-race analogue of the prisoner's dilemma.

## Scope

This is an abstract two-player game with a common belief and synthetic flows. It makes no empirical or trading claim.
