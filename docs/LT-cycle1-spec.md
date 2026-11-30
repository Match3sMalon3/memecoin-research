# LT cycle 1: pre-registration (loopholetape data). DECAY-1, SG-H1c, tracker v0.2 evaluation

Written 30 Nov 2026 **before any outcome column of the loopholetape data was read**. The only data inspection so far was outcome-blind: row counts, quote assets, feature availability and file checksums.

## 0. Data

* **Dataset:** `loopholetape/pumpfun-launches`, revision afb233f3, CC-BY-4.0. Subset `launches`, 51 daily files, 2026-09-27 to 2026-11-16, 2,306,037 launches.
  * Combined sha256 of the daily files' sha256 sums: 7ca8a5b6….
  * The dataset's own recorder used Yellowstone gRPC. The dataset documents capture lag, stalls (`silence_3s`, `create_lag_s`) and known issues (KI-01 to KI-18).
* **Why this data:** it is recent (up to two weeks ago), multi-day, and has point-in-time early features computed at most 10 s after launch, with outcomes labelled under a published rule.
* **Excluded:** the August Trenches data is preserved but not used (Don, 30 Nov).
* **Classic launches:** `quote_asset = 'sol'`, `mayhem = 0`, `decoder_complete = 1`, `features_basis = 'tape_replay'` and `create_lag_s ≤ 1`. That last condition guarantees the f10 features describe the true early state.

## 1. DECAY-1: do early-launch signals keep their predictive value across seven weeks?

* **Unit and target:** classic launches; target `graduated`. Rows with null `graduated` are excluded and counted.
* **Information set at decision time (≤ 10 s after launch):**
  * creator reputation: `f10_rep_n`, `f10_rep_rug`, `f10_rep_grad`;
  * early ownership: `f10_dev_share`, `f10_insider_share`, `f10_bundle_wallets`;
  * early demand: `f10_n_buys`, `f10_rs`;
  * the creator's first buy: `dev_buy_sol`.
  * Missing values are median-imputed, with missingness indicators.
* **Walk-forward design** (code `lab/decay.py`, tests 4/4):
  * Train on 7 days.
  * A **frozen** model is fit once on days 1–7.
  * A **trailing** model is refit each day on the previous 7 days.
  * Every later day is a test day.
* **D1 (decay of a frozen model):**
  * Primary statistic: OLS slope of the frozen model's daily AUC against day index. 95% CI by moving-block bootstrap over days (block length 7, 2,000 resamples).
  * Verdicts: slope CI below 0 means **decay supported**; CI above 0 means **disproved**; otherwise **inconclusive**.
  * Also reported: Page-Hinkley alarms on daily frozen AUC (δ = 0.005, λ = 0.05), and the mean gap (trailing − frozen).
* **D2 (signal-level obsolescence):**
  * For each signal group (reputation, ownership, demand), compute the daily incremental AUC over the other two groups, with a bootstrap CI (200 resamples).
  * Obsolescence rule: a group that was useful at least once is declared obsolete after 3 consecutive non-positive days.
  * Reported descriptively; the rule is fixed now.
* **Input drift:** PSI of each feature, week 1 against each later week.
* **Scope:** graduation is not profit. DECAY-1 measures whether *selection information* persists. Any trading claim needs execution modelling (RC04 engine).

## 2. SG-H1c: first mover beyond crowding, with a selection-on-success control

* **Tracker:**
  * **v0.1** (frozen; primary, for comparability with L27).
  * **v0.2** (exact keys only; secondary).
  * Both run in streaming order over **all** launches. Order is (t0, mint): loopholetape has no slot or index, so the observed rank uses capture time.
* **Families:**
  * Membership window W = 6 h from the family's first observed launch.
  * Left-censoring: a family is eligible only if its first observed launch is on 2026-09-29 or later, giving a 2-day burn-in.
  * A family needs N ≥ 5 classic members within W.
  * Families whose classic members all have max peak below 1 SOL are counted as inactive and excluded.
* **Outcome:** Y = `peak_rs`, the lifetime peak real SOL by the dataset's label rule. This is **not** a fixed 1 h window, because the dataset gives lifetime values only. That is a deviation from cycle 2, stated now. Ties get fractional credit.
* **Crowding-adjusted null (from simulator implication I1):**
  * Assume buyers spread evenly over the family tokens that are live at each moment. A token is live for H = 3,600 s after launch.
  * Token i's null exposure share is s_i = (∫ over [t_i, t_i + H] of dt / n(t)) / Σ_j (same integral for j), where n(t) is the number of live family tokens.
* **Statistics:**
  * **E1** = mean over families of (first member's win credit − 1/N), as in cycle 2.
  * **C1 (primary)** = mean over families of (first member's observed share Y_1/ΣY − s_1).
  * **C2** = mean over families of (first member's win credit − the null-implied win proxy s_1).
  * All with family bootstrap 95% CIs (2,000 resamples, seed 1).
* **Verdicts on C1** (δ = 0.05):
  * CI above 0 and C1 ≥ 0.05: first-mover advantage **beyond crowding** supported.
  * CI below 0: first members do **worse** than crowding alone predicts.
  * Otherwise: inconclusive.
* **Selection-on-success control (H1c-b):**
  * Repeat E1 and C1 on *fast-forming* families: those whose 5th classic member launched within 600 s of the founder, i.e. copying began before the founder's success was likely visible.
  * Comparison with all families is descriptive: CIs side by side, no difference test.

## 3. Tracker v0.2 semantic evaluation (outcome-blind)

* **Development set:** the 160 cycle-2 annotated pairs, used to choose one threshold θ on MiniLM cosine (member text against founder text). θ maximises F1 for "copy, alias or abbreviation" against "generic or ticker collision"; ambiguous pairs are excluded.
* **Test set:** 60 fresh pairs from v0.2 families on loopholetape data, seed 20261201. They are **labelled before** the classifier's scores are computed. Precision and recall are reported at θ.
* **Rule:** the semantic layer is **not** used in SG-H1c this cycle. It is evaluated only.

## 4. Infrastructure (no verdicts)

* **Launch-selection lab** (`lab/selection_lab.py`): a blind, walk-forward environment over the loopholetape launches. Policies see only information available at decision time. Outcomes are revealed after each day closes. An online decay monitor runs on each policy's performance.
* **Adapters:** GMGN read-only (`social/gmgn_readonly.py`, `meme/adapters/gmgn.py`) and Discord (consent-gated). Built and tested; not deployed.

## Amendment A1 (30 Nov 2026, after the first DECAY-1 run; registered before any re-run)

**Defect D20 (my design error): the graduation target is mechanically decided at decision time for most positives.**
* Of 30,241 classic graduations, 18,247 migrated within 10 s.
* 18,064 launches already show `f10_rs` ≥ 80 SOL at the 10 s snapshot, and 18,036 of those graduated. These are mostly creators buying the curve to completion themselves: graduates' median `dev_buy_sol` is 3.4 SOL and their 90th percentile is 85 SOL.
* The first-run frozen AUC of 0.95 therefore largely measures "already graduated". **That run is kept** (`lab/out_decay1*.{json,csv}` renamed `_run1_D20`) and **carries no verdict**.

**Corrected population (decision-time information only):** classic launches with `f10_rs` < 80 SOL, or with `f10_rs` missing. All other DECAY-1 settings are unchanged. The outcome is never used to filter rows.

**SG-H1c declared sensitivity:** members with `f10_rs` ≥ 80 (self-completed curves) are removed from families before E1, C1 and C2 are recomputed. The primary SG-H1c results stand as pre-registered and are reported next to this sensitivity run.

## Amendment A2 (30 Nov 2026, 19:40 CET): referee corrections and new hypotheses, registered before running

### SG-H1c-R: corrections to SG-H1c (the result L31 is preserved; its interpretation is corrected)

* **R0 (interpretation, effective now):**
  * Family eligibility (N ≥ 5 within 6 h, active families) depends on future launches and outcomes. It is **not** information available when the founder launches, so L31 cannot be read as a signal at founder launch.
  * The fast-forming split (copies within 10 min) **does not eliminate selection on success**, because early demand can be visible within minutes.
  * Lifetime peak reserve is not cumulative inflow, and it does not match the 1 h exposure of the null.
* **R1 (do copies respond to visible founder demand?):**
  * Unit: classic launches that start a v0.2 family (rank 1), with founder t0 on or after 29 Sep, and a feature snapshot at age 50–90 s.
  * X = the founder's `f_rs` at that snapshot, in deciles over all such founders.
  * Y2 = at least 1 further classic member launched between the snapshot time and t0 + 600 s. Y5 = at least 4 further.
  * Report P(Y) by decile, plus a logistic slope on log(1 + X) with founder-day-clustered bootstrap CIs (2,000 resamples).
  * A positive slope with CI above 0 means copying responds to visible early demand, so selection on success remains a live explanation even within 10 minutes. No verdict on "selection eliminated" is possible in either direction.
* **R2 (horizon-matched outcome):**
  * Y10 = a member's `f_rs` at its latest feature snapshot with age ≤ 600 s. It is missing if that snapshot's age is below 300 s.
  * Families with any missing member outcome are excluded and counted.
  * Null exposure H = 600 s. Otherwise as SG-H1c: v0.1 and v0.2, W = 6 h, N ≥ 5, active if max Y10 ≥ 1.
  * Statistic: C1. Same verdict rule.
* **R3 (dependence and 15 October):**
  * Recompute C1 (lifetime outcome, as in L31) excluding families whose founder launched on 15 Oct 2026.
  * Report CIs from founder-day-clustered and founder-week-clustered bootstraps, alongside the family bootstrap.

### N1–N3: narrative-game hypotheses (decision variables strictly before the outcome)

**Competing explanations,** recorded for every result:
* network effects: value rises with the number of holders and copies;
* anchoring: the first or most salient name becomes the reference;
* social proof: visible buying draws buying;
* strategic imitation: creators copy what is visibly working;
* attention fragmentation: copies split a fixed audience.

None is assumed. Buying the first token is **not** assumed to be the right strategy.

* **N1 (emergence; run this cycle):**
  * Question: at founder t0 + 60 s, does information available then predict that a new classic founder will start a substantial family (at least 4 further v0.2 classic members within 6 h)?
  * Feature groups, all at the latest snapshot with age ≤ 60 s:
    * demand: `f_rs`, `f_n_buys`;
    * ownership: `f_insider_share`, `f_bundle_wallets`, `f_dev_share`;
    * reputation: `f_rep_n`, `f_rep_rug`, `f_rep_grad`;
    * name salience: name length, word count, all-caps, contains a digit, symbol length;
    * context: hour of day, classic launches in the previous hour.
  * Walk-forward: train on 7 days, with a **1-day label-maturity gap** (labels need 6 h), test on each later day.
  * Verdict: **predictive information exists** if the mean daily AUC of the full model is at least 0.55, with the founder-day bootstrap CI lower bound above 0.55. **Absent** if the CI upper bound is below 0.55. Otherwise **inconclusive**.
  * Daily incremental AUC per feature group (the obsolescence rule) and the calibrated decay monitor are reported. Group increments indicate which competing explanation the data favour; they are **not** identification.
* **N2 (dominance; registered, design only):** given everything observed up to the k-th member's launch, predict which member will hold the largest Y10. It needs denser time series than loopholetape's snapshots provide (GMGN and recorder data).
* **N3 (loss of coordination; registered, design only):** does the dominant member's share of family inflow decline, and is that predictable from new entrants, holder concentration or sells? It needs continuous per-token time series.

### Target and maturity corrections

* **T1 (D20 chronology check):** in the A1 population (`f10_rs` < 80), count graduations with `migrate_dt_s` ≤ 10 s and ≤ 60 s. This verifies that A1 removed outcomes already decided at decision time.
* **T2 (label maturity):** labels mature up to 72 h after launch. DECAY-1 is re-run as a sensitivity with a 3-day gap between the training window and the test day, so the trailing model trains only on matured labels. The frozen model is unaffected (it trains on days 1–7 and is tested from day 11).

## Amendment A3 (30 Nov 2026, 19:55 CET): N1-D, distinctive names only (registered before running)

* **Purpose:** test the lexical-collision rival to L36.
* **Sample:** identical to N1, restricted to founders whose every v0.2 key has **length ≥ 6** and English word frequency **zipf < 2.0** (`wordfreq` 3.x; rare or non-words, so chance collisions with unrelated later launches are unlikely).
* **Settings and verdict thresholds:** same as N1 (AUC 0.55 bounds, day-bootstrap CI).
* **Reading:**
  * The name group's increment shrinks substantially (below half of +0.092) while total AUC stays above 0.55: the collision artefact explained much of the name effect, and the remaining prediction comes from other groups.
  * The name increment persists: name properties carry information beyond collisions (anchoring or salience). Even then, this is not identification.

**Source note:** Telegram is unavailable (Don has no account; Telegram is blocked for him). Telegram's public web previews are not used as a substitute (no unauthorised collection).
