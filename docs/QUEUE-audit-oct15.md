# Queue-flow audit of the 15 Oct trade paths (Issue #2, item 4)

1 Dec 2026. Read-only, aggregate, development data (15 Oct 2026, before HOLDOUT-1).
- **Script:** `gt/queue_audit.py`. The wallet column is not read.
- **Output:** `gt/evidence/queue_audit_oct15.json`. CPU 11.5 s of 60.
- The earlier `gt/queue_capital_check.py` and its output are preserved unchanged. This audit corrects their interpretation (Ledger L55 → L59).

## Field semantics and data quality (verified)

**Age, sol and fees:**
- `age = ts − launch_ts` exactly, in whole seconds. 368 of 27,209 mints have their first recorded trade after age 0.
- **`sol` is the change in the virtual SOL reserve.** Where consecutive rows are continuous, |ΔR1| = sol in 99.999% of rows. It is net of the 1.25% protocol fee, so a buyer's cash outlay is larger than `sol`.
- **`fee_lamports` is the network fee, not the protocol fee:** median 0.04% of `sol` (p10 0.004%, p90 1.0%).

**Curve classes:**
- Only **16,584 mints (61%)** have the classic constant invariant k = 30 × 1.073e9 within the mint.
- **10,625 mints (39%) have a different or varying invariant** (other curve configurations). They were **included in the earlier check** and are excluded here.
- For classic mints, R3 = R1 − 30 holds in 100% of rows.

**Missing rows / ordering:**
- Within classic mints, reserve continuity (each row's pre-trade reserve equals the previous row's post-trade reserve, ordered by (slot, idx)) holds for 97.9% of rows.
- 38,783 breaks indicate missing rows or within-slot ordering issues (D23). The share of windows containing a break is reported per cell; it is at most 1.1%.

**Migration:** the source table contains curve-venue, non-failed rows only (build SQL), so post-migration pool trades are absent by construction.

**Mayhem:** there is no flag in this file. The Mayhem agent cannot be isolated without the wallet column, which this audit deliberately does not use. **Limitation recorded.**

## Corrected statistics (classic mints only)

**Definitions:**
- A mint is "alive at age a" if it has at least one row with age ≤ a. That is the denominator.
- **Net reserve change** = R1 at the last row with age ≤ a + L minus R1 at the last row with age ≤ a.
- **Gross buy and gross sell** = summed `sol` of rows in (a, a + L], reported separately.
- **"Active prior"** = at least 1 SOL of buys in [a − 10, a), *strictly before* a. It is not defined at a = 0, because the old "active at age 0" group was conditioned on contemporaneous trades and has been dropped.

**Selected cells (SOL):**

| Scope | a | L | n | Any trade | Net change p10 / p50 / p90 / p99 | Gross sell p90 / p99 |
|---|---|---|---|---|---|---|
| all | 0 | 5 | 16,217 | 62% | −3.16 / 0 / 1.68 / 11.18 | 9.46 / 26.73 |
| active prior | 10 | 5 | 10,358 | 58% | −2.16 / 0 / 1.38 / 9.01 | 5.11 / 19.48 |
| all | 60 | 5 | 16,486 | 22% | −0.09 / 0 / 0 / 3.03 | 0.36 / 6.14 |
| active prior | 60 | 5 | 1,507 | 86% | −2.80 / 0 / 2.49 / 8.70 | 5.74 / 19.37 |
| active prior | 60 | 2 | 1,507 | 75% | −1.51 / 0 / 1.29 / 6.81 | 2.53 / 8.35 |
| active prior | 300 | 5 | 398 | 88% | −2.84 / 0 / 2.20 / 9.54 | 4.14 / 10.66 |

The full grid (a ∈ {0, 10, 60, 300}, L ∈ {1, 2, 5}, both scopes) is in the JSON.

## Corrections to Issue #1 / L55

1. The earlier check reported **gross** observed buys in hypothetical windows and called them "queue capital". They are neither actual queue positions nor net reserve shifts. **Comparing them to GT-05's X, a modelled net shift ahead of the participant, was invalid.** That sentence of GT-06 §5 is withdrawn.
2. Net reserve changes are **two-sided and centred on 0**. Within 5 s at age 60, even in recently active coins, the net change exceeds +1.65 SOL (the lower edge of GT-05's window) only somewhat above the 75th–90th percentile (p90 2.49). Outflows of similar size are as common.
3. An actual queue position needs the participant's own landed transaction and priority, which this file cannot supply. **What remains missing:** the participant's own order, its priority fee and landing slot, and a Mayhem/agent flag.
4. One day only, descriptive, not calibration, and no profitability implication.
