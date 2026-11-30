# SG cycle 2: results

Date: 30 Nov 2026.
Pre-registration: `docs/SG-cycle2-spec.md`, commit 147a976, pushed before any outcome was computed.
Data: 15 Oct 2026, **development data**. Prospective replication is required before any claim is used in trading.

## 1. Recorder audit (amendment G): registered as L26

* **Source:** the audit was run by Don and relayed by the referee. Claude has not seen the raw JSON; the figures below are as relayed.
* **Random sample:** 299 validated blocks, 2,561 canonical events, 2,203 recorded. Completeness 86.02% (block-bootstrap CI 81.07–90.60%).
* **Reconnect sample:** 99 blocks, 69.58% completeness.
* **Connection and latency:** 502 reconnects. Receipt latency median 7.66 s, p90 34.17 s, p99 67.09 s.
* **Verdict:** the configuration **failed** the sustained completeness gate. Recordings are preserved, not deleted.
* **Consequence:** historical research now relies on canonical reconstruction (backfill from canonical blocks, `replay.py` canonical mode). Execution research uses live information availability only (information mode). Theoretical, source and modelling work continue.
* **Effect on the blind replay:** information mode defaults to an 8 s delay (the measured median). The p90 of 34 s is a mandatory sensitivity case for any execution claim.

## 2. Tracker identification (amendment A)

* **Freeze:** v0.1 is frozen (branch `sg-tracker-v0.1`, blob e51fbe62). Its groups are **lexical families**.
* **Annotation set:** `narrative/annotation/pairs_v1_labelled.csv` has 160 pairs drawn with seed 20261130. Labels were assigned from names and symbols only, by Claude as the single annotator. Don is invited to act as the second annotator.

| Stratum (members in population) | copy / alias / abbreviation | generic | ticker collision | ambiguous | Precision |
|---|---|---|---|---|---|
| Exact key match (22,567) | 44 | 7 | 4 | 5 | **0.80** |
| Containment match (5,911) | 3 | 35 | 0 | 2 | **0.08** |
| Bridge, more than one family matched (8,570) | 8 | 9 | 1 | 2 | **0.44** |
| **Weighted by population** | | | | | **0.60** |

* **Recall probe:** 33 non-ambiguous pairs of launches that share a 4+ character word but fall in different lexical families. 4 of them (12%) are the same narrative split by the tracker, for example three Tesla-roadster coins and two Dacity coins. 3 duplicate draws were dropped.
* **Rule applied:** precision is below the pre-registered 0.70, so every H1/H2 verdict below carries **"identification weak"**.
* **What this means:**
  * Containment matching is almost useless. It mostly links unrelated names that share a substring ("ditto" inside "reddit today").
  * Exact-key matching is usable.
  * The 81.4% "reuse" figure from cycle 1 is a lexical rate. On this sample it overstates verified copying.
* **v0.2 next step:** registered as a separate component. It is not built this cycle. Its first candidate change is to drop containment, which needs no tuning on outcomes. It also needs evidence-learned aliases for splits such as the roadster family.

## 3. SG-H1 v2: launch rank and outcome

Primary run settings:
* Burn-in 4 h; family first seen between 04:00 and 17:00 UTC; family membership window W = 6 h.
* SOL-quoted members only; outcome horizon 1 h; families with at least 5 members.
* 287 families qualified. 16 were inactive (max Y below 1 SOL) and excluded. **271 active families, 3,801 members.**
* 89 members graduated within their window. 389 members have Y = 0 (retained). 5 families have a tied maximum.

| Statistic | Primary (4 h burn-in) | 0 h burn-in | 8 h burn-in | Exact-key only (post hoc) |
|---|---|---|---|---|
| Active families | 271 | 542 | 197 | 221 |
| First member's win rate (tie-adjusted) | 0.261 | 0.228 | 0.272 | 0.266 |
| Exchangeable null, mean 1/N | 0.126 | 0.117 | 0.129 | 0.128 |
| **E1 = win rate minus 1/N** | **+0.135 (CI +0.084 to +0.183)** | +0.111 (+0.077, +0.147) | +0.143 (+0.083, +0.206) | +0.137 (+0.081, +0.194) |
| E3: rank–outcome Spearman | −0.167 (−0.217, −0.119) | −0.140 | −0.148 | −0.182 |
| E4: later members' collective win share | 0.739 | 0.772 | 0.728 | 0.734 |

* **Win share by rank** (primary run): first members win more often than 1/N in every size stratum.
  * Families of 5–9: first members win 0.30 against 0.17 under 1/N.
  * Families of 10–19: 0.21 against 0.08.
  * Families of 20 or more: 0.15 against 0.03.
  * Ranks 2–3 sit near 1/N.
  * Ranks 6 and above win less than their combined 1/N, but still take most wins in large families: 0.69 of wins in families of 20 or more.
* **Verdict:** first-mover advantage over the exchangeable null is **supported within scope, identification weak, development data**.
  * Later tokens still win about three times out of four. Both statements hold together, as the referee anticipated.
  * Outcomes fall with rank (E3 below 0).
* **Not interpreted as canonical identity.** Section 4 explains why 1/N is itself a weak null.
* **Major rival explanation: selection on success.**
  * A lexical family only reaches five members if people keep launching copies.
  * Copies are plausibly launched *because* the first coin attracted attention ("copy on success").
  * Conditioning on N ≥ 5 can therefore select families whose first member did well.
  * This cycle's design cannot separate that selection from a true advantage. SG-H1c (§6) is designed to address it.

## 4. SG-H2 v2: saturation

| | Primary | 0 h burn-in | 8 h burn-in | Exact-key only (post hoc) |
|---|---|---|---|---|
| **H2a:** within-family slope of log(1 + Y) on log(1 + prior launches in the last hour) | **−0.120 (CI −0.230 to −0.005)** | −0.096 (−0.173, −0.016) | −0.142 (−0.261, −0.021) | −0.092 (−0.236, +0.053) |
| **H2b:** token-share slope | −0.011 (−0.022, −0.001) | −0.011 | −0.014 | −0.006 (−0.020, +0.006) |
| Narrative level: elasticity of family total Y with respect to N, across families | 0.80 | 0.72 | 0.81 | 0.87 |

* **H2a verdict:** **supported within scope, marginally** (the upper CI bound is −0.005). Identification is weak and this is development data.
  * The result holds in both declared burn-in variants.
  * It is **not robust** in the post-hoc exact-key-only restriction, where the CI includes 0.
  * Treat it as fragile.
* **How H2a, H2b and the narrative level fit together:**
  * Family total capital rises with the number of launches, but less than proportionally (elasticity about 0.8). That fits growing attention combined with per-token dilution.
  * A member launched into a busier last hour does slightly worse.
  * Neither result separates "attention growing" from "fixed pool fragmenting". That question is SG-H3, registered and not tested.

## 5. Social information: access findings (Don's correction, amendment F)

Research is driven by where memes originate and where trader decisions form. Wikipedia and generic news are **not** used as proxies.

Reachability: **from Claude's workspace, none of these platforms' endpoints are reachable** (tested 30 Nov). The exception is Google's API host, which answered without a key. All collection would run on Don's Mac.

| Platform | Role | Authorised automated access, 30 Nov 2026 | Status |
|---|---|---|---|
| **X** | Primary: KOL calls, contract-address posts, narrative formation | Official free tier is write-only, with no reads. Reads are pay-per-use or paid tiers. | **Not currently observable without paid access** (needs Don's approval and a spending cap). No scraping. Third-party resellers are paid and outside X's terms. Option: human-in-the-loop logging of posts Don sees, with his own observation time stamped. |
| **Discord** | Primary: alpha groups, coordination | The developer policy forbids mining or scraping and disclosing data without consent. Bots see only servers that add them. | **Consent route only.** A research bot added by a server's admins, with disclosure to members, or a server Don runs. No access to private communities without permission. |
| **TikTok** | Primary: mainstream virality, meme origin | The Research API is for non-profit academic researchers with an approved project; commercial use is excluded. | **Not eligible.** Routes are an academic collaborator, human-in-the-loop logging, or public datasets. |
| Reddit | Supplementary | Free Data API only for approved non-commercial use. Self-service credentials reportedly ended in Nov 2025 (secondary source, unverified). | Uncertain. Would need approval. |
| YouTube Shorts | Supplementary: mainstream virality | YouTube Data API v3 free daily quota with a Google Cloud key (Don creates it); search is quota-expensive. Endpoint reachable from Claude's workspace. | Feasible, bounded. Not built this cycle. |
| Instagram Reels | Supplementary | Graph API covers own business accounts and limited hashtag search. | Weak fit. Not pursued. |
| **Trading-terminal discovery** | Where traders discover coins | **DexScreener public API:** free, no key; latest profiles, community takeovers, boosts, ads, and **trending "metas"** (narrative categories with token counts and market cap). 60 requests/min per endpoint. Profiles carry no timestamp, so first-seen time must be recorded by the collector. Commercial and non-commercial use allowed. GMGN, Axiom and fomo: no documented public API found. | **Collector built** (`social/dexscreener_collector.py`, 3/3 offline tests). Runs on the Mac. |
| Telegram | Optional | Not prioritised. | Not pursued. |

**Public timestamped research datasets.** None found that covers October 2026; none was downloaded.
* **Coin-Meme:** pump.fun descriptions, logos and page comments, 2024, graduated coins only. That is outcome-selected and scraped.
* **Pump.fun social-presence dataset** (arXiv 2607.02823): May–June 2026; social-channel presence flags, not posts. Its abstract reports that launches advertising all three social channels graduate far more often than launches with none.
* **Memecoin tweet sample on Hugging Face:** June 2025.

**Mainstream virality vs crypto-native adoption.** Measuring the gap needs one mainstream source (TikTok or YouTube Shorts) and one crypto-native source (X, Discord, terminal feeds), both timestamped by observation. Today the only authorised automated piece is the terminal layer (DexScreener). The YouTube Data API is the most practical authorised mainstream source.

## 6. Research laboratory (amendment E)

* **Blind replay** (`lab/blind_replay.py`):
  * The clock only moves forward. Information mode adds a receipt delay, and outcomes are locked until the end.
  * Lexical-family rows are computed by a streaming tracker that is **tested equal to the frozen tracker on all 46,540 real launches**.
  * 5/5 tests pass: no future rows, no rewind, outcome lock, exact equality with a batch query in canonical mode.
* **Simulator** (`lab/sim.py`, 7/7 tests; sweep in `lab/sim_sweep.json`). **SYNTHETIC: not empirical evidence.**
  * **I1, the crowding confound.** Buyers with no preference, but tokens launching over time, already produce a first-mover win rate far above 1/N: 0.50 to 0.80 across settings. The first token simply faces fewer rivals during its own window. If every token launches at once, the rate returns to 1/N (0.10 with N = 10). **So 1/N is a weak null for SG-H1.**
  * **I2.** Herding (choosing tokens by visible capital) raises concentration (HHI 0.11 → 0.17) but favours no token in advance.
  * **I3.** A late canonical token wins only when identity weight is high: 0.15 of wins at identity weight 3, and 0.35 at 6.
  * **I4.** The empirical first-member win rate (0.26) is far below every crowding-only setting. The closest is "snipers dominant" (most buyers buy the newest token), at 0.33. Falsifiable on chain: among family members, the newest member should capture a disproportionate share of early buy flow.
  * **I5.** Heavy creation fragments capital (HHI about 0.01) without removing the in-window first-mover effect.

## 7. Registered next (not run)

* **SG-H1c (crowding-adjusted null).** Replace 1/N with each member's expected share given how many family members were live during its window, assuming exposure-proportional allocation. Also compare families whose N ≥ 5 is reached **before** the first member's outcome is observable, which addresses selection on success.
* **SG-H4 (sniper flow to the newest token, from I4).** Share of family buy volume going to the newest member within 60 s of each new launch, against a time-matched null.
* **SG-H3:** the interaction between attention growth and fragmentation (already registered).
* **v0.2 tracker:** drop containment matching, add evidence-learned aliases, then re-measure precision on a fresh annotation set before any use.
