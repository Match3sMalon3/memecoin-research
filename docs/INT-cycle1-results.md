# Integration cycle 1: research terminal, SG-H1c corrections, narrative-game hypotheses, thesis analysis

Date: 30 Nov 2026. Pre-registration: amendment A2 to `docs/LT-cycle1-spec.md` (commit cef008d), pushed before any of these runs. Preserved without change: L31–L33, the D20 run 1 files, and every earlier result.

## 1. Integrated research terminal (`terminal/`, 4/4 tests; every component suite passes)

`python3 -m terminal <command>` gives one workspace (SQLite) and one pipeline over every component:

| Command | Components |
|---|---|
| `demo` | End-to-end synthetic world: social posts → topic discovery and virality (MIE) → narrative-to-token association → v0.2 families → trader-thesis scoring → information-stamped paper decisions → paper execution (constant product, 1.25% fees, real-SOL sell limit) → resolution only after the horizon → decay monitor → caller bias report. Competition simulator reference included |
| `ingest` | GMGN, DexScreener, manual log and TikTok laboratory adapters into the evidence store (Discord writes live through its consent-gated bot) |
| `discover`, `theses` | Topics, virality and alerts as of any time; thesis components with caller bias diagnostics |
| `families`, `select`, `simulate` | Tracker over loopholetape or October data; launch-selection lab with calibrated decay monitor; simulator presets |
| `status`, `ledger` | Workspace contents; the prospective paper-decision ledger (information hash, horizon, outcome) |

* **What the synthetic demonstration verified:** the pipeline runs end to end in about 2 s and is deterministic.
* **Observability holds:** a thesis posted 5 minutes after launch is invisible to a decision taken at 5 minutes and visible at 10.
* **The ledger holds:** it never resolves before the horizon, or before the outcome is observable.
* **Bug D22, caught and fixed:** the demo's attention grid started 1 h late, so early decisions saw zero attention.
* **The synthetic world's returns mean nothing:** it is generous by construction.
* **Execution engine:** historical October coins still go through `rc04/engine.py` (block-level, measured latency and failures). The terminal's paper fill uses the same cost constants. Assumption A9 (the paper fill's exit state is the observed state shifted by our own buy) is recorded.

## 2. Operational GMGN collection

* **Setup steps:** `docs/GMGN-setup.md` (about 10 minutes for Don). Create an API key with a request-signing public key, delete the private key, then validate and collect.
* **Validator:** `social/gmgn_validate.py` measures, per route: status, latency, rate-limit headers, schema, field missingness and **observation lag** (our observed time minus the item's creation time).
* **Not yet observed:** endpoint availability, free-plan limits and schemas are **not yet observed** by us, because Claude's workspace cannot reach `openapi.gmgn.ai`. They are measured when Don runs the validator.

## 3. SG-H1c referee corrections

* **R0 (interpretation, now in force):** L31 is preserved but cannot be read as a launch-time signal. Family eligibility uses future launches and outcomes. **Selection on success is not eliminated.**
* **R1: copying responds to visible founder demand. Supported.**
  * Sample: 36,469 v0.2 founders with a snapshot about 60 s after launch.
  * The probability of at least one copy in the rest of the first 10 minutes rises with the founder's real SOL at that snapshot: **8% in the bottom decile, 35% in the top decile.** The probability of at least four copies rises from 1% to 8%.
  * Logistic slope on log(1 + SOL): +0.57 (day-clustered CI +0.53 to +0.62) for at least one copy, and +0.76 (+0.70 to +0.83) for at least four. v0.1 gives the same.
  * **Consequence:** copiers react within a minute to visible demand (strategic imitation and social proof). The earlier reading of the fast-forming split, "copies began before success was visible", was wrong in substance.
* **R2: horizon-matched outcome** (real SOL at about 10 minutes, with a 10-minute exposure null).
  * C1 = +0.141 (CI +0.091 to +0.191, day-clustered +0.089 to +0.191) on v0.2; v0.1 gives +0.131.
  * **But only 204 families qualify.** 6,821 are excluded because some member lacks a snapshot at 300–600 s. The dataset keeps scoring mainly tokens that stay alive, so this subset is strongly selected. Direction consistent; weight low.
* **R3: excluding 15 Oct; clustering.**
  * v0.2 C1 = +0.131. Family CI +0.124 to +0.139; **day-clustered** +0.120 to +0.142 (48 days); **week-clustered** +0.119 to +0.140 (8 weeks).
  * v0.1: +0.117 (day +0.098 to +0.134; week +0.091 to +0.141).
  * The result does not depend on 15 Oct or on a few days.
* **Corrected reading of L31:** within families that grow large, the first observed member captures more capital than crowding alone predicts. Copies arrive *because* early demand is visible. Whether the founder's advantage is anchoring or focal-point coordination, rather than simply having been selected for early demand, is **not identified**.

## 4. Narrative-game hypotheses

* **N1 (emergence): predictive information exists within scope.**
  * Question: at founder t0 + 60 s, can we predict that the founder starts a family of 5 or more within 6 h?
  * Sample: 160,264 founders, base rate 3.7%. Walk-forward with 7 days of training and a 1-day maturity gap.
  * Mean daily AUC 0.770 (CI 0.758 to 0.782). The frozen model scores 0.741. One calibrated decay alarm (5 Nov).
  * **Incremental value by group:**

| Group | Mean incremental AUC | Days with CI above 0 | Status |
|---|---|---|---|
| Name properties (length, words, caps, digits) | **+0.092** | 33 of 41 | Never obsolete |
| Demand | +0.021 | 22 of 41 | Flagged obsolete 27 Oct |
| Reputation | +0.018 | 12 of 41 | |
| Ownership | ≈ 0 | | |
| Context | ≈ 0 | | |

  * **Main rival explanation, unresolved:** short, generic names collide with unrelated later launches by chance, so part of N1 is **an artefact of lexical matching**, not imitation.
    * Exact-key precision is 0.77, and errors are likely concentrated in generic names.
    * Next test: N1 restricted to distinctive names (key length ≥ 6, not a dictionary word), and N1 with families verified by context.
* **N2 (dominance) and N3 (loss of coordination):** registered with designs. They need dense per-token time series (GMGN collection, recorder), which loopholetape's snapshots do not provide.
* **Competing explanations,** recorded for each test: network effects, anchoring, social proof, strategic imitation, attention fragmentation. R1 is direct evidence of strategic imitation and social proof at the creator level. None of the others is identified yet.

## 5. Trader-thesis analysis (`meme/theses.py`, 4/4 tests)

* **Components:** authenticity, cultural appeal, audience expansion, competition, market structure, timing, invalidation.
* **Detection:** fixed English and Chinese cue lists, plus similarity to prototype sentences with the multilingual MiniLM (Apache-2.0); GMGN's user base is substantially Chinese-speaking.
* **Bias diagnostics, from snapshots only:**
  * performance at fixed horizons from the first snapshot at or after call time + h (never inferred backwards);
  * promotional incentive (caller holding at first snapshot, and reductions afterwards);
  * retrospective rationalisation (thesis text hash changing between snapshots);
  * publication and survivorship (calls that vanish from the feed).
* **Evaluation:** thresholds must be evaluated on a hand-labelled sample of real call-outs before any test. **No real call-outs have been collected yet.**

## 6. Prediction targets

* **T1 (D20 chronology):**
  * In the A1 population, 422 of 12,205 graduations (3.5%) still migrated within 10 s, and 1,783 (14.6%) within 60 s. Median time to migration is 336 s.
  * A1 removed most outcomes already determined at decision time, but not all.
  * Next runs add the decision-time-observable exclusion "migrated by the decision time".
* **T2 (label maturity):** DECAY-1 re-run with a 3-day gap. Frozen AUC 0.8946 vs 0.8943; verdict unchanged (inconclusive, no alarms). Maturity was not driving the result.
* **Roadmap:** graduation stays a structural outcome. Next targets in order:
  1. independent demand (non-creator, non-bundle buys), which needs trade-level data: recorder or GMGN holder classes;
  2. future selling pressure (`dev_first_sell_dt_s` and rug labels exist in loopholetape);
  3. executable upside and downside with the RC04 engine;
  4. net return.

## 7. Next cycle (within mandate)

1. Run the GMGN validator and collector (needs Don's key); hand-label 100 real call-outs; evaluate the thesis extractor.
2. N1 on distinctive names, to test the lexical artefact.
3. First non-graduation target: future selling pressure, with the decision-time migration exclusion.
4. Connect the terminal to recorder data (information-mode replay) for paper decisions on live flow.

## Addendum (30 Nov 2026, 20:05 CET): N1-D and source status

* **N1-D (A3):** with distinctive names only, N1 holds (AUC 0.774; name-group increment +0.113). The lexical-collision artefact does **not** explain N1 (L38).
* **Post hoc (labelled):** long, sentence-like names spawn the most families. 25% of copies within 6 h come from the founder's own creator wallet; 15.5% of large families are pure self-relaunches. "Family" therefore mixes imitation by others with serial self-relaunch. The next registered test counts only copies by other creators.
* **Sources:** GMGN API on hold (it requires a $100 balance). Telegram unavailable (no account). Remaining free, authorised sources: DexScreener (supplementary), loopholetape, our recorder, the TikTok laboratory, and Discord with consent.
