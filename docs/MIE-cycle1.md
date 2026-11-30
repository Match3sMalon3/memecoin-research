# Meme Intelligence Engine: cycle 1 (audit, evidence interface, first adapter)

Date: 30 Nov 2026. Code: `meme/` (engine), `social/` (DexScreener collector), integrated with `narrative/` (lexical families) and `lab/` (blind replay). SG-H1 and SG-H2 continue as separately registered tasks (`docs/SG-cycle2-*`); nothing here alters them.

## 1. Source-code and dependency audit (static only: no third-party code was run)

All four repositories were cloned at the commits below into an isolated folder and read. None was installed, built or executed.

| Repo (commit, date) | What it actually is | Credentials and security | Platform compliance | Verdict |
|---|---|---|---|---|
| **anotb/x-signal** (ceb281d, 2026-09-10; MIT; TypeScript, about 6.4k lines; 5 runtime deps: MCP SDK, express, cors, playwright-core, zod) | A local Docker service that drives a **signed-in Chromium** to read X searches, timelines, threads and lists. It intercepts X's internal `/i/api/graphql` responses. Read-only, with SQLite storage, monitors and exports. Well engineered: loopback-only ports, a privacy-check script, and a security policy telling users never to commit cookies. | It copies the **full X session cookies** from a Chrome profile, through a companion extension, into a Docker volume. Anyone who obtains that volume or a backup gets the account. | X's terms forbid crawling or scraping in any form without X's prior written consent, and allow access only through X's published interfaces. Automated reading through a logged-in browser is outside those interfaces. Its own README says it does not intend to bypass X's controls, but it does not make the access authorised. | **Not deployed.** It conflicts with the "no unauthorised collection" rule and puts Don's account at risk. Concepts only (query grammar, durable jobs, an export outbox). The authorised X routes are the paid official API (needs Don's approval) and the manual log adapter (built, §3). |
| **VladUZH/harken** (d0710a4, 2026-07-22; MIT; Python; httpx, feedparser, fastapi, pydantic; 14 test files) | Self-hosted social listening for a **tracked keyword**. Sources: HN, Bluesky, Stack Overflow, RSS (no key); Reddit, Mastodon, X API v2 and YouTube Data API (keyed). Output is sentiment and themes. | Keys come from `.env`. X uses a bearer token for the paid API. | Uses official APIs: compliant. | **Concepts reused, code not copied:** normalised record, content-hash ids, source isolation, per-source scan state. **Gaps for our purpose:** it is keyword-first, so it cannot discover unlisted topics; it is sentiment-centred; and it keeps a single `created_at` and a single `score`, with no observation time and no snapshot history. Our store fixes all three. |
| **Mizuri0x/discord-monitor** (824d398, 2026-03-09; MIT; a single 135-line `main.py`; discord.py, httpx; 1 commit, by an author named bankskills-dev) | A real bot (bot token, not a self-bot) with the privileged message-content intent. It matches **fixed keywords** and forwards matching messages to webhooks or Telegram. | A bot token in `.env`. | A legitimate pattern **only in servers whose admins add the bot**. Forwarding message content off-platform needs the members' informed consent under Discord's developer policy. | **Not used as is.** Our Discord adapter (next cycle) will: run only in consenting servers; store locally with hashed authors; never forward content; feed topic discovery rather than keyword alerts. Don must create the bot application; the admins of each server must consent. |
| **trendsmcp/TrendWatch** (e5e1c25, 2026-11-29; MIT; requests, PyYAML; 50 commits, all by `trendwatch-bot` auto-updates) | It exists. It is a thin client to a **proprietary API** (`api.trendsmcp.ai`) run from GitHub Actions on a **predefined keyword watchlist**. | Needs an account key. | The data provenance (how it obtains TikTok or Google data) is not disclosed. | **Not adopted.** The free tier is 100 requests a month (its own quota module); keywords are predefined; the provenance is opaque. |

**Hugging Face resources** (verified on the Hub):

| Resource | Licence | Use this cycle |
|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Apache 2.0 | **Used.** Embeddings for topic discovery, running on CPU. |
| `cardiffnlp/twitter-roberta-base-sentiment-latest` | CC-BY-4.0 | Not used. Virality is deliberately not reduced to sentiment; it stays an optional later feature. |
| `lingbow/tiktok-trending-hashtags-music` | **CC-BY-NC-4.0** | **Used**, as the historical virality laboratory. Revision 4f11b97: US only; daily top-100 hashtags; 2024-05-23 to 2025-07-09; 107,698 hashtag rows across 7-, 30- and 120-day ranking windows. **Non-commercial:** research use only. It cannot feed a commercial product. |

## 2. What was built (`meme/`, 9 of 9 deterministic tests pass)

| Layer | Module | Key property |
|---|---|---|
| Common evidence interface | `evidence.py` | Separate `source_ts` and `observed_ts`; queries run on observed time only. Engagement counts are an **append-only snapshot table**: never overwritten, never back-filled. Authors are salted hashes. An `availability` flag records whether observation time was observed or assumed. |
| Source adapters | `adapters/tiktok_trending.py` (first viable; run), `adapters/dexscreener.py` (reads the collector), `adapters/manual_log.py` (human-in-the-loop route for X, Discord and TikTok) | Each adapter states how its timestamps are obtained. |
| Semantic topic discovery | `topics.py` | Online clustering in observation order. **No keyword list.** Assignments are never revised. A novelty score is recorded at each topic's birth. |
| Virality measurement | `virality.py` | velocity, acceleration, breadth (independent units), communities, diffusion entropy, new communities, novelty, persistence, saturation (repeat share), and snapshot-only metric growth. All are computed from evidence observed up to time t. |
| Emerging-narrative discovery | `virality.emerging_alerts` | A fixed rule (young, accelerating, broad, multi-community). **Every alert is scored** as confirmed or false, and never-alerted topics are kept. |
| Narrative-to-token association | `association.py` + `engine.py` | Candidate topics must have evidence **before** the launch. Two **independent** methods: semantic (embedding) and lexical (normalised keys). Tokens without a narrative and narratives without a token are both kept. |
| Independent verification and predictive value | `verification.py` | Time-ordered train/test split; blockchain-only baseline against baseline plus narrative features; paired bootstrap of the AUC difference. A synthetic test confirms it detects real information and does not invent it. |

## 3. First adapter run: TikTok virality laboratory (historical; not memecoin evidence)

Settings were fixed before the run: MiniLM, topic threshold 0.60, a 1-day window, and the 7-day ranking only.

* **Volume:** 11,721 hashtag items and 35,900 daily ranking appearances, grouped into **4,395 discovered topics** (1,941 with more than one hashtag). This took about 55 s on CPU.
* **Diffusion cannot be measured here.** The data contains one country (US) and has no authors. The community condition was therefore dropped, and breadth counts distinct hashtags, not people. This is a property of the source, not a result.
* **Pre-declared alert rule:** 132 alerts, of which **4 were confirmed and 128 false (precision 0.03)**. "Confirmed" requires the topic to stay active for 3 more days *and* exceed its alert-time velocity. On a top-100 list, velocity is capped by how many of the topic's hashtags fit on the list, so this criterion is harsh. **The rule as specified fails on this source.**
* **Exploratory, post-hoc and not a verdict:**
  * Excluding the first 14 days (left-censoring: every topic looks new at the dataset's start), 106 alerts remain.
  * Of those, **50% persist 7 or more days, against 24% of all topics born after day 14.**
  * This is a candidate signal for a pre-registered test, not a finding.
* **Missed narratives:** 1,132 topics were never alerted yet persisted 7 or more days.
* **Defect D19, recorded and fixed:** the first run (summary kept in `meme/out_tiktok_summary_run1_defective.json`) had two problems:
  * it tripled snapshots, because the 7-, 30- and 120-day rankings were mixed;
  * it set the velocity threshold at 0, because zero-activity windows were included in the quantile.

## 4. Scope limits (honest status)

* **Overlap with the blockchain data:** none. The TikTok laboratory covers 2024–2025 and the blockchain data is 15 Oct 2026. **Whether narrative intelligence adds predictive information beyond blockchain-only baselines has not been tested.** The harness exists; the data overlap does not. Overlap can only come from prospective collection: the DexScreener collector and the manual log, running alongside the recorder.
* **X:** not currently observable through authorised automated access without paid API use (needs Don's approval). The manual log is the authorised route available now.
* **Discord:** needs a bot application from Don and consent from the admins of each server. Adapter next cycle.
* **TikTok live data:** the Research API is academic-only. Available routes are the manual log and the historical laboratory.
* **Mainstream vs crypto-native gap:** this needs simultaneous mainstream and crypto-native evidence. Not yet possible for the reasons above.

## 5. Next bounded cycle (proposed)

1. Pre-register on the TikTok laboratory, with a burn-in: alert → persistence lift against base rate, using the alert rule fixed now.
2. Discord adapter for consenting servers (bot application created by Don), local-only and with hashed authors.
3. Start the DexScreener collector on the Mac. After two or more weeks of overlap with recorder data, run association plus the incremental-value harness against a blockchain-only baseline. Pre-register first.
4. Decide on the X route: manual log now, or an approved, spend-capped paid API.
