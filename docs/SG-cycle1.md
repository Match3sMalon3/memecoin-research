# SG cycle 1: reverse-engineering practitioner expertise from Spyzer's guide

Status: cycle 1 complete (extraction, research graph, attention model, one prototype component). No outcome analysis has been run. Hypotheses SG-H1 and SG-H2 are pre-registered below, before any results.
Date: 2026-11-30. Branch: Spyzer practitioner track (parallel to RC01–RC06, all of which are preserved unchanged).

## 0. Source and handling

| Item | Detail |
|---|---|
| Primary source | "A complete (meme)coin guide" by Spyzer. PDF of 132 pages, dated 15 Apr 2026 (Medium post). The PDF is kept in the workspace only; it is not committed, because the author's notice restricts adaptation. |
| Secondary source | YouTube course transcript (3h35m) with no usable timestamps. It is a single text block with only occasional mm:ss markers, so references in this document are **PDF page numbers**. |
| Third source | ChatGPT's analysis supplied by Don. It is used to check coverage, not as evidence. |
| Copyright | Everything below is paraphrased. There are no long quotations. |
| Evidence status | Every claim in the guide is **self-reported practitioner testimony** unless marked otherwise. The guide presents its worked examples as anecdotes: Peanut (PNUT), TRILLIONS, ASTER, neobank 2K→40K, $150→$100k+, the Japanese ape/Ukon story. They are survivor-selected; the author himself notes that losses are rarely posted (p.35). |
| Author incentive | The author earns from an affiliate code for the fomo app and from donations (p.51, p.72). Sections that recommend the app are therefore discounted. |

### Publication history, reach and adoption (task 5): status

* Publication date: 15 Apr 2026, from the Medium post supplied by Don. A secondary article from July 2026 repeats that date.
* The same secondary article describes a "140-page" playbook from an "on-chain analytics platform" with quantitative rug-probability frameworks. The PDF we hold has 132 pages and contains no such frameworks. That article is therefore **unreliable on content**, so it is not used for reach either.
* Reach and adoption are **not verified**. We have no free source for views, downloads or follower counts over time. The Pump.fun poll cited in the guide (p.38: 81.5% chose community conviction, 236k views) is a screenshot reported by the author and has not been verified.
* Following Don's instruction, no causal claim is made from dates. A "meta evolution" study needs a prospective time series of attention to the guide and of trading behaviour. That is design item D-3 in §5.

## 1. Practitioner knowledge base (task 1)

Field key:
* **C**: the author's claim (paraphrased).
* **M**: mechanism.
* **I**: information required at decision time.
* **F**: mathematical form.
* **P**: proxies we can compute.
* **K**: conditions.
* **A**: strongest competing explanation.
* **X**: falsification method.
* **D**: data availability.
* **R**: implementation requirements.

Edge type uses the four-edge typology: **Inf** (informational), **Ana** (analytical), **Beh** (behavioural), **Qnt** (quantitative).

### SG01: Attention is the value driver (p.30–35, p.41–42). Ana

* **C:** Memecoin value is attention converted into buying. Utility and ownership coins add value accrual on top of attention.
* **M:** Buy flow is proportional to the rate of new attention reaching people who have capital and access.
* **I:** Attention measures that exist outside the chain.
* **F:** Inflow F_n(t) = κ·M(t)·A_n(t) (see §3).
* **P:** On-chain: unique new buyers per minute. Off-chain: none historically.
* **K:** Regime M(t) is supportive.
* **A:** Coordinated bundles or KOL cohorts manufacture apparent attention (SG07). Price then leads "attention" instead of following it.
* **X:** Prospectively, does an exogenous attention spike (news, Wikipedia pageviews) Granger-lead new-buyer counts for name-matched coins, compared with placebo-matched names?
* **D:** No historical social data. Free candidates must be checked: Wikipedia pageviews API and GDELT.
* **R:** Prospective collector (D-1) plus the family tracker (built).

### SG02: Vamping and canonical identity (p.33–34). Ana / Inf

* **C:**
  * A copy coin with the same meme splits momentum.
  * Capital rotates to whichever coin carries the *correct* identity, e.g. the ape's real name.
  * Three factors resist vamping: (a) a creator publicly tied to the coin; (b) discovery platforms surfacing one leader; (c) product gravity such as fees or buybacks.
  * The system is structurally built for churn.
* **M:** A coordination game. Holders need a focal point (Schelling). The focal point is set by canonical-identity signals, not by being first.
* **I:** Who launched the coin, what the true name of the meme subject is, and what the discovery platforms are ranking.
* **F:** Logit share s_i = exp(β·q_i + γ·e_i)/Σ_j exp(β·q_j + γ·e_j). Here q_i is canonical identity and e_i is earliness.
* **P:**
  * Family tracker: rank in family, family size, prior-window counts.
  * Name-to-evidence match.
  * Creator-wallet history from RC06 data.
* **K:** The family exists, i.e. attention is real.
* **A:** Pure first-mover liquidity advantage. Under that account the first coin wins whatever its name.
* **X:** SG-H1 (pre-registered, §6). If canonical identity matters, the winner is not predicted by rank alone. Rank-1 dominance at the exchangeable-null rate would be evidence against first-mover.
* **D:** Names and symbols are available for 15 Oct (46,540 launches). Canonical identity needs external evidence.
* **R:** Built (narrative/families.py). Alias mechanism added for evidence-learned canonical names.

### SG03: Narrative spill-over from crypto's own discourse (p.35). Inf

* **C:** The single most repeated word in coverage of a big launch becomes a coin (TRILLIONS after Plasma; the "Hyperliquid killer" phrase).
* **M:** Lexical salience becomes a focal point.
* **I:** Term frequency in a timestamped corpus.
* **F:** Salience z_w(t) = (count_w(t) − μ_w)/σ_w. A launch is predicted when z_w is high.
* **P:** The evidence-lead feature in the tracker (evidence_first_ts, evidence_lead_s).
* **A:** The word coin appears because of retrofitted storytelling; most high-salience words never produce a winner.
* **X:** Prospective. Among launches whose key matches a high-z term, compare outcomes with matched non-matching launches. Failed narratives must be counted.
* **D:** Needs a news or social corpus (GDELT is a candidate).
* **R:** Evidence interface built; corpus collector not built.

### SG04: Bundle and supply-concentration checks (p.21–28). Ana

Heuristics:
* No single non-pool holder above ~3.5%.
* Avoid coins where most holders are flagged as bundlers or fresh wallets.
* 3–5 wallets funded from one source is a red flag.
* Volume below ~80% of market cap suggests bundling.
* The author states bundlers usually beat on-chain traders.

Analysis:
* **M:** A bundler sets the floor and owns the exit.
* **F:** HHI or top-k share of non-pool supply; funding-graph clusters.
* **P:** RC06 already has coordinated-wallet clusters and funding (kol/fund.py, cluster.py).
* **A:** Concentration is endogenous to early success, so selection runs in reverse.
* **X:** An outcome-blind feature at time t predicting forward net P&L for a late entrant. This links to RC05 (H2: abstain-when-exposed), which is already **supported**. That result is consistent with SG04's direction.
* **D:** Available (Oct). **R:** Mostly built (RC05/RC06).

### SG05: Information-deficiency edge (p.76–77, p.46–47). Inf

* **C:** The author's best trades came from private verification of a dev before it became public (Reddit history, Discord membership, reputable followers). Position size should scale with how private the information is.
* **M:** Asymmetric information, followed by repricing once the information goes public.
* **F:** Expected edge ∝ Pr(info true) × (V_public − P_t) × Pr(not yet priced).
* **P:** None on chain. The repricing jump at information release would be visible as a discontinuity in price paths.
* **A:** Hindsight. Many "verifications" fail, and the survivors are what get remembered.
* **X:** Not testable without the information timeline.
* **D:** None. **R:** Out of scope for automation. Recorded as a human-in-the-loop edge.

### SG06: Group information networks (p.43–45). Inf

* **C:** 20 filtering peers multiply discovery and close asymmetries such as a hacked dev account.
* **F:** Discovery rate scales with peers × filter precision.
* **A:** Group chats also act as coordinated pump venues.
* **D:** None. **R:** Not automatable now.

### SG07: KOL cohort bundling and exit liquidity (p.49–50); follow-notification abuse in the fomo app (p.57). Inf / Beh

* **C:** A KOL group bundles at launch and posts in turn so the attention looks organic. A followed user makes a small public buy to trigger notifications while selling from private wallets.
* **M:** Information cascade, which the insider monetises.
* **P:** RC06-A found persistent profits sit with coordinated, speed and creator wallets. That is **consistent** with the mechanism, not proof of it.
* **X:**
  * In coordinated clusters, look for sequential sell timing aligned with external posts.
  * Needs post timestamps; on-chain only, a sell-into-inflow pattern can be tested.
* **D:** Partial (on chain).

### SG08: Earliness from post age versus launch age (p.45–46). Inf

* **C:** If the earliest posts are about as old as the coin, you may still be early. If the posts are days old and the market cap is already high, many people are ahead of you.
* **F:** e = (t − t_first_post)/(t − t_launch).
* **P:** Tracker: secs_since_family_first serves as an on-chain earliness analogue.
* **D:** Social side none.

### SG09: Market structure, trend and confirmed reversal (p.61–66). Qnt

* **C:**
  * Higher highs and higher lows define an uptrend; a break of the last higher low is a bearish structure break.
  * Lines are meaningless on a coin a few hours old; they only become meaningful after days.
  * Buy confirmed uptrends late rather than catching bottoms.
* **F:** Swing-pivot sequence over body prices (p.71: anchor on candle bodies, not wicks, in illiquid coins). State machine {up, down, range}.
* **P:** Computable from paths.parquet for coins with multi-day life (the minority; graduated coins only).
* **K:** Horizon of days. Not applicable to our scalping RCs.
* **A:** Trend persistence is just survivorship. Coins that keep trending are the ones that survive to have charts.
* **X:** Time-series momentum test on graduated coins at the 1h/4h/1d horizon (task 6). Prospective multi-day data is needed; one day of October data is insufficient.
* **D:** Insufficient now, because the recorder data is too short. **R:** Pivot detector (not built).

### SG10: Fibonacci retracement entries with confluence (p.66–72). Qnt

* **C:** Enter in the 0.5–0.786 retracement of a completed swing. Confluence of signals (prior ATH, trendline, round number, high volume) raises confidence. Invalidation is a close below 0.786, waiting longer in memecoins because of wicks. The author offers a self-fulfilling justification.
* **F:** Entry zone [L + 0.214(H−L), L + 0.5(H−L)]. Score = number of confluent levels within ε.
* **A:** Any retracement band would perform the same; the "golden" ratio is not special.
* **X:** Compare against placebo ratios (0.45/0.55/0.70/0.85) on the same swings. If 0.618 is special, its bounce rate exceeds the placebos'.
* **D:** Multi-day paths needed (as SG09).

### SG11: Market-regime dial (p.73–75). Qnt / Beh

* **C:**
  * Read regime from the majors and trench activity: how high fresh launches go, and volume.
  * In good regimes take more risk; in cold weeks do less.
  * Rotate memecoin → utility → ownership → cash as conditions worsen.
* **F:** Regime index R(t) = f(BTC trend, daily graduations, the 90th percentile of max market cap among the day's launches, volume). Policy: size = g(R).
* **P:** Graduation counts and launch peak distribution per day; computable once the recorder holds many days.
* **A:** Regime is only visible in hindsight (the author concedes this, p.74).
* **X:** Does R(t−1) predict the next day's distribution of launch outcomes (persistence)? A prospective, multi-week test.
* **D:** Needs multi-week recorder data (accumulating since 29 Nov).

### SG12: Cycles within cycles / do less when the market gives less (p.74). Beh

* **C:** In a cold spell, reduce trading activity rather than increase it.
* **X:** Same data as SG11. This is consistent with RC05's finding that abstention adds value.

### SG13: "Would I buy it now, and how much" rule (p.77, p.81). Beh

* **C:** The amount to sell is your current holding minus the amount you would buy fresh at today's price. A launch thesis expires; re-evaluate.
* **M:** Removes the endowment and disposition effects.
* **F:** Target position w*(t) = h(info_t, P_t). Trade = w*(t) − w(t). Holdings are path-independent.
* **X:** It is a decision rule, not a market claim. It is testable only as a policy, i.e. that a path-independent exit beats an anchored one. It can be expressed in the rc04 engine as a re-entry-equivalence exit.
* **D:** Available (engine).

### SG14: Scale out on the way up; take life-changing profits immediately (p.80–81). Beh

* **F:** Partial-exit ladder. Sell fraction f_k at multiples m_k.
* **X:** Engine policy comparison, ladder vs all-or-nothing, on a common entry set. Variance reduction is expected even if the mean is unchanged.
* **D:** Available (Oct, development data).

### SG15: Stop on an unexplained −40% drop (p.82). Beh

* **F:** Exit when the drawdown is at least 40% and no news has arrived. Without news data this reduces to a 40% stop.
* **X:** RC01 and RC04 already evaluated SL/TP families, and all were net negative in scalping scope. This rule is untested at longer horizons.

### SG16: Community coins and the long game (p.36–42). Ana / Beh

* **C:**
  * Durable memes need a persistent community.
  * Coins a few days old have flushed out bundlers.
  * Look for posting that happens whether or not the price is up.
* **F:** Hazard of a coin's "death" falls with sustained engagement that is independent of price.
* **P:** On chain: unique-holder growth and buyer retention during drawdowns (buyers who add on down days).
* **X:** Multi-day survival analysis on graduated coins (task 6).
* **D:** Multi-day recorder data needed.

### SG17: Easy-to-explain relative valuation (p.39, p.46–47). Ana

* **C:** A large and simple valuation gap against a comparable reprices fast (ASTER against the Hyperliquid token, about 120×; the neobank coin against a 50M comparable).
* **F:** Gap g = log(mcap_comparable/mcap_i). Repricing speed rises with g and with simplicity.
* **A:** Selection. Most "comparable" stories never close the gap.
* **D:** Needs a curated comparable set. Out of scope for cycle 1.

### SG18: The skill gap (p.75). Qnt

* **C:** Within seconds of news, experienced multi-wallet traders already hold a large share of a new coin at a tiny market cap.
* **Status:** Independently **consistent with our own findings**:
  * RC04-A: accessibility only "plausible".
  * RC05: no net-positive policy in scope.
  * RC06-A: persistent profits concentrated in speed and coordinated wallets.

  This is the one claim our data already speaks to, and it agrees.

### SG19: Self-reported performance (p.35, p.47, p.48, p.81). Evidence grade E0

* The PNUT arithmetic, 2K→40K, $150→$100k+, and the loss of seven figures.
* **E0 means anecdote, unverifiable.** These are not used as evidence for any mechanism.

## 2. Research dependency graph (task 2)

Nodes are principles (SG), data (D), components (C) and our prior cycles (RC). Edges mean "requires" or "informs". The four edge types are kept separate. **Earlier RC failures sit on the Qnt/Beh scalping path only and are not evidence against the Inf or Ana edges.**

```mermaid
graph LR
  subgraph Inf[Informational]
    SG03; SG05; SG06; SG07; SG08
  end
  subgraph Ana[Analytical]
    SG01; SG02; SG04; SG16; SG17
  end
  subgraph Beh[Behavioural]
    SG12; SG13; SG14; SG15
  end
  subgraph Qnt[Quantitative]
    SG09; SG10; SG11; SG18
  end
  Dlaunch[(D: launches name/symbol, Oct)] --> C1[C1 family tracker - BUILT]
  Dsoc[(D: timestamped social/news - NOT AVAILABLE historically)] --> C1
  Dsoc --> SG03 & SG05 & SG07 & SG08 & SG01
  C1 --> SG02 & SG03 & SG08
  Dpaths[(D: paths.parquet, Oct 1 day)] --> SG14 & SG15 & SG13
  Dmulti[(D: multi-day recorder, accruing)] --> SG09 & SG10 & SG11 & SG12 & SG16
  Dwal[(D: wallets/funding RC06)] --> SG04 & SG07
  RC05[RC05: abstention helps] -. consistent .-> SG04 & SG12
  RC06[RC06-A: profits with speed/coordinated] -. consistent .-> SG18 & SG07
  RC04[RC04-B: exits net negative] -. scope: scalping only .-> SG14 & SG15
  SG02 --> H1[SG-H1 pre-registered]
  SG02 --> H2[SG-H2 pre-registered]
  SG11 --> RCM[future: multi-day regime cycle]
```

Order in which work can proceed, given the data:
* **Now (Oct dev data):** SG02 via SG-H1/H2; SG14 ladder vs all-out in the engine; SG04 is already partly covered.
* **Weeks of recorder data:** SG09, SG10, SG11, SG12, SG16 (task 6, longer horizons).
* **Prospective social collection:** SG01, SG03, SG07, SG08.
* **Not automatable:** SG05, SG06 (human edges, documented).

## 3. Attention and narrative model (task 3)

State variables for narrative n:
* A_n(t): attention intensity.
* N_n(t): number of family tokens.
* C_{n,i}(t): capital in token i.
* H_{n,i}(t): holder inventory (cost basis distribution).
* M(t): market regime.

1. **Emergence.** A_n follows a self-exciting point process. Exogenous shocks μ_n(t) (news, celebrity, crypto-native salience) are amplified by retelling: A_n(t) = μ_n(t) + Σ_{s<t} φ(t−s)·dA_n(s), with branching ratio b < 1 in normal regimes. A narrative is *born* when b·(attention mass) clears a threshold.
2. **Token creation.** Launches arrive at rate λ_n(t) = α·A_n(t)·π(t), where π is the expected creator payoff (launch fees and bundle profits). Because creating a token is close to free, λ responds quickly; this is the churn the guide describes (p.34). Observable as family_n_prior_{300,3600}s.
3. **Vamping as a coordination game.** Holders choose among N_n tokens. Payoffs rise with the eventual capital share of the chosen token. Equilibria are focal: share_i ∝ exp(β·q_i + γ·e_i + δ·d_i), where q is canonical identity, e is earliness and d is distribution (platform surfacing). With no strong focal signal, capital fragments: max share falls roughly like 1/N_n, and every token underperforms. That is the guide's "split momentum".
4. **Conversion.** Inflow F_n(t) = κ·M(t)·A_n(t). The total is split by the shares in item 3. κ is low for attention that does not reach capital (non-crypto virality without an on-ramp).
5. **Holder inventory.** Early holders' unrealised gains G = Σ (P_t − basis)·q form supply overhang. The price path is determined by F against overhang release; bundlers have zero-cost basis (SG04).
6. **Saturation.** dλ/dt stays positive while dF/dt goes negative once A_n peaks. Late launches meet falling inflow and rising N, so expected per-token capital C/N collapses.
7. **Failed narratives** are first-class outcomes. They occur when (i) A_n spikes but κ·M is low; (ii) N_n explodes with no focal point; or (iii) the first token is bundled (overhang greater than inflow). Every evaluation must include families that never produced a graduate.

Observable implications on chain (the tracker supplies the covariates):
* Within a family, outcome concentrates in one member: max share far above 1/N.
* Hazard of success falls with prior family density (saturation).
* Rank 1 is **not** the winner when canonical signals point elsewhere.

## 4. Prototype component (task 4): narrative/families.py (built and tested)

**Inputs:**
* Launches (ts, slot, idx, mint, name, symbol).
* Optional timestamped Evidence (ts, source, text).
* Optional time-stamped aliases (key → canonical key, known-from ts).

**Outputs:** per launch:
* family_id and rank_in_family.
* family first ts and mint; seconds since family first.
* Prior family counts in the last 300 s, 3600 s and 86400 s.
* also_matches (bridges).
* Evidence first ts, evidence lead in seconds, and prior evidence count.

**Information-availability contract:**
* Only strictly earlier launches (by slot, then idx) and strictly earlier evidence are used.
* Past rows are never relabelled.
* Families are never merged.

**Tests** (narrative/tests_families.py): 11 out of 11 pass, deterministic.
* Normalisation.
* Family rank and time windows.
* One-directional containment (documented limitation).
* Degenerate names.
* **Prefix invariance** (synthetic, 4 cuts).
* **Input-order independence.**
* **No evidence look-ahead**, including the same-second exclusion (TRILLIONS synthetic example, p.35).
* Never-merge rule.
* **Time-respecting alias** (Japanese ape / Ukon synthetic example, p.33).
* Window counts.
* No chain drift (v0.1 default).

**Descriptive run on 15 Oct** (development data; outcome-blind: no prices, volume or graduation read):

| | v0.1 (default: founder keys only) | v0 (keys grow with members) |
|---|---|---|
| Launches | 46,540 | 46,540 |
| Unassignable (no usable key) | 1,015 | 1,015 |
| Families | 8,477 | 7,832 |
| Launches with rank above 1 (a later copy of a family) | 81.4% | 82.8% |
| Largest family | 715 ("Trump$$$") | 808 ("Monkey Mine", inflated by chain drift) |
| Median time from family's first launch to a copy | 8.2 h | 9.9 h |
| Prefix invariance on real data (5k/20k/40k cuts) | pass | pass |
| Runtime | about 1.2 s | about 1.3 s |

What the real data showed about the component, not about markets:
* **Chain drift.** In v0, a family's matchable keys grew with every member and absorbed unrelated names. Fixed in v0.1, and the v0 output is preserved for comparison.
* **The one-directional limitation is visible.** "Auda City" (earlier) and "Dacity Coin" (later) end up in separate families of 275 and 526 launches. This needs either evidence-learned aliases or a symmetric substring index; that is a v0.2 candidate, to be decided before any outcome test.
* **Copying is pervasive.** About four in five launches on 15 Oct reuse an earlier launch's core name or symbol. This is descriptive only: it says nothing about which copies won.

## 5. Social and historical data limits; prospective collection design

* **Historical X/Telegram data:** not available free. Not used, and no scraping. **Recorded as a hard limit.** SG01, SG03, SG05, SG07 and SG08 cannot be tested on October data.
* **Free sources to be checked** (reachability from the sandbox or Don's Mac is not yet verified):
  * Wikipedia pageviews API (historical, daily or hourly).
  * GDELT (news, 15-minute intervals).
  * Token metadata URIs (IPFS JSON; often carry the creator's X and Telegram links, which gives a canonical-identity proxy for SG02).
* **Design items:**
  * **D-1, evidence collector:** append-only JSONL of (ts_observed, source, text_hash, text, url). ts_observed is the collector's clock, never the post's claimed time, which preserves information availability.
  * **D-2, metadata fetcher:** for each recorder launch, fetch the metadata URI once at launch + 60 s and store the fetch ts. This yields twitter/telegram/website presence and handle reuse across a family.
  * **D-3, meta-evolution panel:** weekly snapshot of attention to the guide (where measurable) and of behaviour (family copy rate, rank-1 share, hold durations). Descriptive time series only; no causal claim without an identification strategy.

## 6. Pre-registered hypotheses (outcome-blind; written before any outcome data was joined)

Common settings:
* Unit: family as assigned by tracker v0.1 (founder keys), with **at least 5 members within 24 h of the family's first launch**.
* Outcome: maximum real SOL raised on the curve (r3) within 24 h of each member's launch. Graduation is reported as a secondary outcome.
* October data is development data: results are exploratory and replication on recorder data is required (BRIEF v1.1).

**SG-H1 (first mover vs focal point).**
* H1a (first-mover): rank-1 is the family's top member in a share of families significantly above the exchangeable null E[1/N].
* H1b (non-first focal point): in more than 50% of families the top member is not rank 1.
* Test: a permutation test on rank labels within each family, with bootstrap over families.
* Neither direction is assumed.

**SG-H2 (saturation).**
* Claim: a member's probability of reaching the family's top decile of outcome falls with family_n_prior_3600s, controlling for hour of day and rank.
* Model: logistic regression with family fixed effects, which handles family heterogeneity.
* Pass threshold: slope below 0 with 95% CI excluding 0.

**Not pre-registered now:** anything needing social data (SG01/03/07/08) and multi-day horizons (SG09–12, SG16).

## 7. Next bounded cycle (proposal; needs Don's approval)

1. Decide on v0.2 symmetric containment, outcome-blind, then freeze the tracker.
2. Run SG-H1 and SG-H2 on October development data and report all six verdict categories.
3. SG14 ladder exit in the rc04 engine.
4. Verify reachability of Wikipedia pageviews, GDELT and metadata URIs; build D-1 and D-2 if reachable.
5. Re-run on recorder data once the 300-block completeness audit passes.
