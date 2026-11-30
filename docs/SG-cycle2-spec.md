# SG cycle 2: pre-registration (SG-H1 v2, SG-H2 v2, SG-H3 registered only)

Written 30 Nov 2026, **before any outcome column was joined to tracker output**. It incorporates the referee amendments of 30 Nov (A–H) and Don's correction on social intelligence (§7).

Commit order is the evidence of pre-registration: this file is committed and pushed before `narrative/sg2_outcomes.py` exists.

## 1. Tracker freeze (amendment A)

* **Primary tracker:** v0.1 = `narrative/families.py` at commit 2b07dd4 (blob e51fbe62). It is copied unchanged to branch `sg-tracker-v0.1`.
* **Terminology:** its groups are called **lexical families**: groups of launches sharing a normalised name or symbol key. They are not verified narratives.
* **The 81.4% figure** is a lexical reuse rate, not a copying rate.
* **Auda City / Dacity Coin:** kept as separate lexical families and recorded as an uncertain association. No symmetric substring rule is added.
* **v0.2:** a separate experimental semantic classifier, registered under `narrative/semantic/`. It enters economic tests only after its precision and recall have been measured on the annotation set (§4).

## 2. Observation-window barrier (amendment C): verified

* **Data coverage:** the October data covers one UTC day only. Launches run from 15 Oct 00:00:01 to 23:59:59; curve trades run from 00:00:00 to 23:59:59. **No launch has a 24-hour window.** The 24 h outcome from cycle 1 is withdrawn.
* **Common horizon:** h = 3,600 s from each member's launch.
* **Family membership window:** W = 6 h from the family's first observed launch f0.
* **Eligible families (primary):** f0 between 04:00 and 17:00 UTC.
  * The 04:00 start is a 4 h burn-in. No lexical match may appear in the first 4 h of data (the tracker guarantees this, because the family did not exist before f0).
  * The 17:00 end means every member launched by f0 + 6 h has a full 1 h window before 24:00.
* **First observed is not verified first.** Rank means *observed* rank. Launches on 14 Oct or earlier are unobserved, and any family may have older members. The burn-in reduces this risk but does not remove it.
* **Pre-declared sensitivity runs** (reported whatever they show): burn-in 0 h (f0 from 00:00 to 17:00) and burn-in 8 h (f0 from 08:00 to 17:00).

## 3. Outcomes and units

* **Tracker input:** all launches, with any quote mint, because all launches are visible to traders.
* **Outcome set:** SOL-quoted members only (quote mint WSOL; 36,897 of 46,540 launches). Other quote tokens have reserves in other units.
  * N = number of SOL-quoted members within W. Rank is the tracker's observed rank among all launches.
  * The "first member" in H1 is the earliest SOL-quoted member.
* **Outcome Y:**
  * Y is the maximum real SOL on the curve (r3 / 1e9) over the mint's landed curve trades in [launch ts, launch ts + 3600].
  * **Y = 0 for tokens with no landed trade.** Failed and inactive tokens are retained.
* **Graduation:** G = 1 if the curve completes within the window. A graduated token's Y is its value at completion. Post-graduation PumpSwap outcomes are **not** used (D15).
* **Ties:**
  * The family winner is argmax Y.
  * k tied maxima (for example several graduates) each receive credit 1/k.
* **Active families:** families with max Y below 1 SOL are counted and reported as *inactive*, but excluded from the primary H1/H2 estimates. Their result is fixed by ties and carries no rank information.
* **Mayhem caveat:** r3 includes the agent's real SOL. The agent's flow is near-balanced (L15 context), so its effect on the maximum r3 is noted as a limitation, not corrected.
* **Family eligibility:** N ≥ 5 SOL-quoted members within W.
* **Size strata:** 5–9, 10–19, 20 or more.

## 4. Annotation set (amendment A): outcome-blind

* **Sample:** a stratified random sample (seed 20261130) of tracker pairs, each pairing a member with its family founder:
  * 60 exact-key matches;
  * 40 containment matches;
  * 20 bridge launches (also_matches not empty).
* **Recall candidates:** 40 pairs of launches in *different* lexical families that share a word token of 4 or more characters.
* **Labels:** decided from name and symbol only, with no outcome fields loaded:
  * `copy` (same meme or concept);
  * `generic` (common word, independent concepts);
  * `ticker_collision` (same ticker, unrelated names);
  * `abbreviation`;
  * `alias` (different string, same subject);
  * `ambiguous`.
* **Annotator:** Claude, as a single annotator. Flagged as such; a second annotator (Don) is invited.
* **Metrics** (ambiguous labels excluded and counted):
  * Precision = copy / (copy + generic + ticker_collision), computed per stratum.
  * Recall proxy = share of recall candidates labelled copy, alias or abbreviation that the tracker split.
* **Rule:** if lexical precision is below 0.70, H1/H2 verdicts carry the label **"identification weak"**.

## 5. Hypotheses

### SG-H1 v2: launch rank and outcome, accounting for family size (amendment B)

First-mover advantage and collective dominance by later tokens are **not mutually exclusive**, and both are reported.

* **Statistic E1 (primary):** mean over active families of (w_first − 1/N), where w_first is the first member's tie-adjusted win credit. 95% CI by family bootstrap (2,000 resamples, seed 1).
* **Statistic E2:** win share by observed rank r = 1, 2, 3, 4–5, 6 or later, against the mean exchangeable null 1/N, within each size stratum.
* **Statistic E3:** mean within-family Spearman correlation between rank and Y, weighted equally by family, with bootstrap CI.
* **Statistic E4:** collective share for later members, 1 − mean w_first (descriptive).
* **Verdicts** (minimum meaningful effect δ1 = 0.05):
  * E1 CI above 0 and E1 ≥ 0.05: first-mover advantage **supported within scope**.
  * E1 CI below 0: **disproved within scope** (first members win less often than chance).
  * CI includes 0: **inconclusive**.
  * CI above 0 but E1 below 0.05: positive but small.
* **Interpretation limits:** a later winner is not evidence of canonical identity. Identity, distribution, manipulation (bundling, KOL cohorts) and chance remain separate hypotheses, and none is tested here.

### SG-H2 v2: saturation vs attention (amendment D)

* **H2a (token level):** within families, y = log(1 + Y) falls as x = log(1 + family_n_prior_3600s), with log(rank) and hour-of-day dummies as controls.
  * Estimator: family-demeaned OLS (within estimator), active families only. 95% CI by family bootstrap (2,000 resamples).
  * Supported if the slope is negative and its CI excludes 0; disproved if the slope is positive and its CI excludes 0; otherwise inconclusive.
* **H2b (token share, descriptive):** the same model with y = Y / ΣY over the family.
* **Narrative level (descriptive only):** across families, log(1 + ΣY) against log N. This separates narrative capital growth from token-share dilution. Increasing copy activity could mean growing attention or a fixed capital pool being split; H2 alone cannot distinguish the two.

### SG-H3 (registered, not tested this cycle)

* **Claim:** the interaction between narrative capital growth and token share. In families whose total capital rises with launch count (attention-expanding), a member's share falls less with prior density than in families whose total capital is flat (fragmentation).
* **Requirements:** a measure of narrative capital that is not built from the same members' Y, ideally off-chain attention, and multi-day data.

## 6. No optimisation

* Every threshold above is fixed now: h, W, burn-in, N ≥ 5, the 1 SOL activity floor and δ1.
* No other variants will be run, apart from the declared sensitivity runs.
* Negative, null and inconclusive results are reported in full.

## 7. Social intelligence (Don, 30 Nov): scope correction

* **Priority sources:** X, Discord and TikTok.
* **Supplementary sources:** Reddit, YouTube Shorts, Instagram Reels and trading-terminal discovery feeds.
* **Telegram:** optional.
* **No irrelevant substitutes:** Wikipedia and generic news are **not** used as proxies for where memes originate or where trader decisions form.
* **Framing:** cycle 1's "cannot be automated" becomes **"not currently observable through available data and authorised access."**
* **Details:** access findings and collector design are in `docs/SG-cycle2-results.md` §5.
