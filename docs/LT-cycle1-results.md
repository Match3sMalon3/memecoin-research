# LT cycle 1: results, plus source investigation (GMGN, Axiom, Fomo, X, Discord, Yellowstone)

Date: 30 Nov 2026.
Pre-registration: `docs/LT-cycle1-spec.md`. Commit add7f59 was pushed before any outcome was read. Amendment A1 (commit 02d3200) followed defect D20 and was registered before the re-run.
Main data: `loopholetape/pumpfun-launches`, revision afb233f3, CC-BY-4.0: 2.31M launches from 27 Sep to 16 Nov 2026.
August Trenches data: preserved (partial download, checksums recorded), not analysed, not a dependency (Don, 30 Nov).

## 1. Results

### SG-H1c: first mover beyond crowding, with a selection-on-success control (51 days)

| Tracker | Active families | First member's win rate | 1/N | Crowding-null share | E1 (win − 1/N) | **C1 (share − crowding null)** | Fast-forming families: C1 |
|---|---|---|---|---|---|---|---|
| v0.1 lexical (primary) | 2,197 | 0.356 | 0.137 | 0.154 | +0.219 (+0.198, +0.239) | **+0.115 (+0.104, +0.127)** | +0.165 (+0.149, +0.182), n = 932 |
| v0.2 exact keys | 5,217 | 0.366 | 0.129 | 0.148 | +0.237 (+0.223, +0.249) | **+0.130 (+0.122, +0.138)** | +0.177 (+0.167, +0.188), n = 2,609 |
| v0.1, self-completed curves removed (A1) | 2,178 | | | | +0.219 | +0.116 (+0.104, +0.128) | +0.165 |
| v0.2, self-completed curves removed (A1) | 5,165 | | | | +0.237 | +0.131 (+0.123, +0.138) | +0.177 |

* **Verdict:** **supported within scope.** The first observed member of a lexical family captures more of the family's capital than crowding alone predicts.
* **Robustness:**
  * It holds for both trackers.
  * It holds after removing self-completed curves.
  * It is **stronger, not weaker**, in families whose copies began within 10 minutes, before the founder's success could plausibly be visible. Selection on success does not explain it.
* **Replication:** this replicates L27 on 51 days of different, more recent data.
* **Limits:**
  * "First" is first *observed* (after a 2-day burn-in).
  * The outcome is the lifetime peak reserve, not a fixed window.
  * Families are lexical: v0.2 precision 0.77 on blind test pairs.
  * The effect is on *share of family capital*. It says nothing yet about whether buying the first member is profitable after costs.
* **Simulator, for interpretation:** crowding alone produces some first-mover effect. The measured excess is beyond that.

### DECAY-1: do early-launch signals persist across seven weeks?

* **Defect D20 (my pre-registration error):** 60% of graduations completed within 10 s, mostly creators buying the curve to completion. Run 1 (frozen AUC 0.95) is preserved **without a verdict**. The corrected population excludes launches already at 80 SOL or more at the 10 s snapshot, using decision-time information only.
* **Corrected run:** 1,076,723 classic launches; graduation base rate 1.13%; 44 test days.
  * **D1:** the frozen model's AUC stays flat, 0.880 in the first test week and 0.898 in the last. Slope +0.0005 per day (CI −0.0004 to +0.0016): **inconclusive**, with no decay detected and no Page-Hinkley alarm.
  * **D2 (obsolescence rule):**

| Signal group | Mean daily incremental AUC | Days with CI above 0 | Status |
|---|---|---|---|
| Ownership (insider, bundle, dev share) | +0.007 | 27 of 44 | Persistent |
| Reputation | +0.002 | 6 of 44 | Flagged obsolete from 10 Oct by the rule, but never materially useful |
| Demand | ≈ 0 | 1 of 44 | Never useful beyond the other groups |

  * **Input drift:** the creator rug-reputation feature's distribution shifts steadily (PSI 0.03 → 0.30 by week 8), yet its predictive contribution was never large. Inputs changing does not mean value is lost.
* **Diagnostic (post hoc):**
  * Most of the predictive power is real SOL already committed in the first ~2 s (`f10_rs` AUC 0.88, `f10_insider_share` 0.89).
  * Graduation rates by early real SOL: 0.08% below 1 SOL, 13.6% at 20–40 SOL, 45% at 40–80 SOL.
  * In other words, *capital committed at launch, mostly by insiders and bundles*.
  * This relationship is **structural and stable** over seven weeks, not a fading meta. It is also not obviously an edge for an outside buyer, who enters after that capital (see RC04/RC05).
* **Scope:** graduation is not profit.

### Tracker v0.2 and the semantic layer (blind evaluation)

* **Lexical precision:** exact-key families (no substring matching) score **0.77** on 53 fresh non-ambiguous test pairs (7 ambiguous excluded). That clears the 0.70 bar; v0.1 scored 0.60.
* **MiniLM layer** (θ = 0.62, chosen on the cycle-2 dev set): precision 0.83, recall 0.85. A small gain.
* **Where it fails:**
  * It drops true aliases whose strings differ: "Jail Abdulrahman Alfozan" vs "The OpenAI Spy", and "2026 ED138" vs "The Diamond Planet".
  * It keeps look-alike strings: OTTER/OTTERPRENEUR, zetacoin/ZetaChain.
* **Conclusion:** names alone cannot establish narrative identity. That needs contemporaneous context, which is what the social sources are for. The semantic layer stays experimental and is not used in tests.

### Launch-selection lab (infrastructure, no verdict)

* **Setup:** blind walk-forward over 51 days, with outcomes released only after each day closes.
* **Trailing logistic model (top 2%):** median daily graduation lift 17.3×. Adding family features gives 17.6×, so family features add nothing for graduation.
* **"Avoid serial ruggers" rule:** creators with 3 or more earlier launches and rug share below 0.5 have lift **0.09**. Experienced serial creators who don't rug rarely graduate.
* **Defect D21 (fixed):**
  * The uncalibrated Page-Hinkley monitor fired 10 alarms on ordinary daily noise.
  * The calibrated monitor, standardised on its warm-up period, is now the default and fires once per policy (9–10 Nov).
  * Test added: it stays quiet on a stable but noisy series and fires after a real shift.

## 2. Source investigation (relevance to traders first, then access)

| Source | What traders use it for | Authorised access found (30 Nov) | Status |
|---|---|---|---|
| **GMGN** | Discovery (Trenches, trending), holder and participant classes (smart money, KOL, rat trader, bundler, sniper), **call-outs**: public token calls with thesis text, call-time price and market cap, multiple since the call, and the caller's holding | Official Agent API: read routes need an API key only; trading routes need a separately configured request-signing key. Ed25519 key pair; the user uploads the public key at gmgn.ai/ai. Free plan bucket 5/5; per-route weights from the official skill docs. The demo key is for testing only. Earlier in 2026 the API was in whitelisted internal testing | **Read-only adapter built** (`social/gmgn_readonly.py` + `meme/adapters/gmgn.py`, 5/5 tests): refuses trade and cooking routes; refuses to start if a private key is present; never writes the key; snapshots stored at observation time. Needs Don's API key; runs on the Mac (unreachable from Claude's workspace) |
| **Axiom** | Pulse discovery, Twitter tracker, wallet tracking | No public API (stated by a third-party data vendor). Unofficial SDKs log in with account tokens (reverse-engineered), which is **not authorised** | **Not observable through authorised access.** Do not use the unofficial SDKs |
| **Fomo** | Public trades, theses, leaderboards | No public developer API, SDK or documentation. Public trade theses and leaderboards exist inside the app | **Not observable automatically.** Routes: a consented trader study, or a partnership request |
| **X via third-party providers** | KOL posts, narrative formation | TwitterAPI.io: sign-up credit up to about $1, **expiring after 31 days**. Sorsa: **100 free requests that never expire** (one-off, not recurring). SocialData: **no free plan**. TwexAPI: per-endpoint pricing. All sell public X data **without an X developer account**, while X's terms forbid crawling or scraping without its prior written consent | **No genuinely recurring free access.** Provenance sits outside X's terms. Not used without Don's explicit decision. The manual log remains available but is not Don's job |
| **Discord** | Alpha groups, coordination | Bot in consenting servers only | **Adapter built** (`meme/adapters/discord_bot.py`, 5/5 tests): consent registry with withdrawal, hashed authors, no forwarding. Deployment needs a bot application and admin consent |
| TikTok | Mainstream virality | Research API academic-only (L-cycle MIE) | Historical laboratory only (L30) |
| DexScreener | Supplementary promotional activity and market verification | Free public API | Collector built; demoted to supplementary |

### Acquisition architecture (Yellowstone gRPC)

* **outsmartchad/solana-trading-cli** (MIT; static read only; the Davidewolfy repository was not touched):
  * Streams pump.fun, PumpSwap and other programs over Yellowstone gRPC at *processed* commitment.
  * It **excludes failed transactions** (`failed: false`).
  * It reconnects without replaying from the last slot, so gaps are possible.
  * It has no PostgreSQL storage.
  * It needs a Yellowstone endpoint. Free plans don't include one (Alchemy's free plan excludes it; Triton requires a $125 prepaid deposit; Chainstack starts at $49 a month).
  * **Verdict:** this does not fix our completeness problem within the free constraint. Its parsing patterns are a useful reference.
  * The loopholetape dataset itself shows what a Yellowstone capture still needs: lag and stall marks, plus replay.
* **berkbyte/solana-monitor** (MIT): a geopolitical dashboard fork.
  * Its "velocity" is sources per hour plus word-list sentiment; Token Radar is a 4 × 25-point heuristic.
  * **Reusable concept:** cross-stream convergence, meaning the same entity appearing in independent streams. That is now a candidate MIE metric.
  * Token Radar is kept only as an unvalidated benchmark idea.

## 3. Registered next

* **DECAY branch (registered):** apply `lab/decay.py` with the calibrated monitor to every new signal before it is used. Re-run DECAY-1 when loopholetape publishes new days.
* **SG-H1d:** does the first-member share advantage survive as *executable* value (RC04 engine, fees, latency) on loopholetape, which has no trade-level data, plus our recorder? Requires trade-level data; design only.
* **Narrative identity:** link GMGN call-outs and Discord evidence to families (MIE association), so identity is judged with context rather than by string.
