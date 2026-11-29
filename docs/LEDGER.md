# Memecoin edge research — LEDGER

Every hypothesis tested, its verdict and its scope. Verdicts (BRIEF rule 2): supported within scope / disproved within scope / inconclusive / implementation defective / data unavailable / not accessible to us. Dead ends are not retried without a new reason written here. Detail lives in `claude/memecoin-wallet-persistence-findings.md`, `claude/memecoin-rule-backtest.md` and `claude/memecoin-RC01-frozen-spec.md`.

| ID | Hypothesis | Data | Verdict | Key evidence and limits |
|---|---|---|---|---|
| L01 | Some non-insider wallets profit persistently | Jun–Jul 2026, 580 clean wallets | Supported within scope, weak data | Rank corr 0.57 between periods. Data misses buys and has partial coverage. |
| L02 | Winners profit from their audience (followers buy after them) | Jun–Jul | Disproved within scope | Buying 10s after their buys equals buying before (4.07 vs 4.11 SOL). |
| L03 | Many "winners" are wallet rings or side wallets | Jun–Jul + funding traces | Supported within scope | Half of persistent winners have a 2-second co-buying twin; one personal wallet funded 7 of 35 traced clean winners. Rings earned 14% of volume vs 4% for clean solo wallets. |
| L04 | Wallet skill persists in Oct 2026 | 15 Oct, 690 wallets | Supported (relative); inconclusive (absolute) | Morning winners made +2.7% gross in afternoon, about break-even after 1.25%/side fees. One day only. **Re-audit flag (D05).** |
| L05 | Trade-flow entry+exit rules profit at ≥1 block delay | 15 Oct, 6,000 strategies | Disproved within scope (one day) | Best rules tuned on even hours lost 2–3% on odd hours after fees. **Re-audit flag (D05): buy-flow filters counted Mayhem-agent buys as demand.** |
| L06 | Same-block execution makes these rules profitable | 15 Oct | Not accessible to us (hypothetical) | +5.2% after fees is a simulated upper bound. **Re-audit flag (D05).** |
| L07 | A US-session pocket is profitable at bot speed | 15 Oct | Inconclusive | +1.2% at 1 block, +0.7% at 4 blocks, one day. **Re-audit flag (D05).** |
| L08 | "Avoid the first minute" is part of the edge | Jun–Jul vs 15 Oct | Disproved within scope (did not replicate) | Held in Jun–Jul (agent rows excluded there); reversed on 15 Oct (agent rows included). **Re-audit flag (D05): the two datasets were not treated alike.** |
| L09 | Fast loss-cutting distinguishes winners | Jun–Jul + 15 Oct | Supported as an association only | Mechanical part and causality untested; RC01 tests the causal version. |
| L10 | Free single-connection public feed records the complete event stream | Claude workspace, 25 min, 29 Nov, 100 canonical blocks | **Disproved within scope** | 88.7% of canonical TradeEvents recorded in random slots (95% CI 84.6–91.8%); 33% in slots around reconnects. Every gap coincides with a server-side drop (6 in 25 min) and loses 40–69 slots (~16–28 s). The 0.5% "break" rate from `check_coverage.py` on the same data does not measure this (D06). |
| L11 | Two parallel connections to the same endpoint close the gaps | Claude workspace, 12 min, 77 canonical blocks | Inconclusive (short test; improved, not closed) | Random slots 197/197 (CI 98.1–100%); reconnect slots 58.9% (CI 54.1–63.5%). Drops are often simultaneous on both connections, so redundancy within one endpoint cannot close them. |
| L12 | Don's Mac recording (13.5 h, 28–29 Nov, free endpoints) is complete enough for exit research | `validate_blocks.py` on the Mac, 29 Nov 04:53 UTC: 40 random + 80 reconnect-adjacent canonical blocks | **Disproved within scope** | Random slots: 193 of 355 canonical TradeEvents recorded = **54.4%** (95% CI 49.2–59.5%); 14 of 40 blocks missed. Receipt delay p50 10.5 s, p90 26.9 s, p99 45.6 s (vs p50 1.8 s from Claude's workspace on the same endpoint). 1,975 reconnects logged (PublicNode timeouts included, so the reconnect stratum is diluted; the random stratum is the estimate). Coverage checker on the same data: 16.4% breaks, again understating loss (D06). Data preserved, not deleted; excluded from RC01 testing. Cause not yet isolated: Mac/home network throughput, Python 3.9 transport, or endpoint treatment of a lagging client. |
| RC01-dev | Sell-absorption exit beats fixed hold on identical entries | 15 Oct dev data, odd hours (holdout within dev) | Development only, no verdict | Parameters frozen (see spec). X3−X1 paired: −0.001 SOL/entry at 1 block (CI −0.042 to +0.038), +0.004 at 4 blocks (−0.034 to +0.042). Leakage-null check: not beyond the null. Not an acceptance test; prospective test pending. |

## Implementation defects (now barrier checks)
| ID | Defect | Effect | Fix / status |
|---|---|---|---|
| D01 | Latency measured on whole-second timestamps | Look-ahead: void +16.6% / +26% results | Fills by block and in-block order, strictly after trigger |
| D02 | PumpSwap pools in different price units | Absurd profit marks | Graduated tokens valued only up to graduation |
| D03 | Corrupt token amounts in Slinky21 rows | Wrong position sizes | Rebuilt as SOL ÷ price, checked against market cap |
| D04 | Coverage checker excluded zero-fee trades and chained on the SOL side | Reported 15% missing on Don's 6h recording; mostly artifacts | Token-side chain, all trades included |
| D05 | 15 Oct studies treated the Mayhem agent's trades (24% of rows, 39% of tokens) as participant trades | Buy-flow and wallet features in L04–L08 include synthetic house trades whose price impact is ~10.8× their SOL | RC01 uses non-agent flow. L04–L08 flagged for re-audit; verdicts not changed until re-run. |
| D06 | `check_coverage.py` reports reserve-chain *breaks*, not missing events | One break per token per gap, and tokens with no later trade never register: 0.5% breaks vs 11.3% events missing on the same data | Use `validate_blocks.py` (canonical-block comparison) for completeness. Checker kept as a cheap continuity monitor only. |
| D07 | Recorder keeps only "Program data:" log events | Confirmed real but small: on Don's validation 8 of 1,231 pump transactions had truncated logs and 3 of 876 canonical events in the reconnect sample were absent from the logs (0.3%); none lost in Claude's 177 blocks | Monitored by `validate_blocks.py` (`log_truncated_txs`, `events_in_logs` vs `canonical_events`) |
| D08 | Recorder does not store quote mint, Mayhem flag or in-block transaction index | Non-SOL curves are assumed to be dropped by the v_sol>0 filter (unverified: the recorder never stores quote mint, so a non-SOL event with v_sol>0 would enter the data in the wrong units); ordering must be inferred from receipt order (0.2–0.4% discordant pairs vs in-block order) | Full IDL decoder written (`validation/fulldec.py`); recorder change deferred to avoid interrupting the running recorder |
| P01 | Process: RC01 leakage-null barrier (B3) ran after dev holdout results were read | Barrier order in BRIEF section 4 not respected for dev results | Dev results carry no verdict; for the prospective test all barriers run before results are read |
| P02 | Provenance: the command that built `paths.parquet` was not saved | Dev dataset not reproducible | Resolved 29 Nov: `data_build/rebuild_paths.sql` reproduces all 3,084,591 rows exactly (EXCEPT ALL = 0 both ways). Note `is_dev` = creator **or** payer. |
| B5-v1 | Barrier 5 (reserve consistency) failed at 23.6% on first run | Diagnosed: Mayhem-agent trades move virtual SOL ~10.8× the SOL paid (on-chain verified). Participant trades: 0.33% off, constant product holds exactly | Check v2 runs on participant trades and reports agent trades separately. Recorded here per rule 6 (diagnosed, not re-thresholded). |

## Data findings
- **System address identified.** `BwWK17…de6s` is the `sol-vault` PDA of pump.fun's Mayhem program (`MAyhSm…MD4e`), derived and verified (seeds `["sol-vault"]`). It holds ~75,800 SOL (29 Nov). Mayhem mode is pump.fun's opt-in AI trading agent that trades new coins in their first 24 h, funded from pump.fun's balance sheet and paying no protocol fees. The earlier "protocol buyback" guess was wrong.
- **Economic function, measured.** On 15 Oct the agent made 375,103 buys (32,990 SOL) and 370,855 sells (33,034 SOL): near-balanced, so it is activity, not net demand. On chain, each agent trade moves real SOL reserves by the SOL paid but moves *virtual* SOL reserves by ~10.8× (10 consecutive trades, ratio 10.5–11.2; token side exact). Its price impact is therefore an order of magnitude larger than its capital. On 15 Oct, 61% of trades in agent-touched coins were the agent's. Consistent with the upstream pumpdatafun dataset card, which warns that the Mayhem program moves the virtual SOL reserve.
- **Reserve-changing ≠ demand.** Agent trades must stay in the price path (they move the price we would trade at) but must be excluded from any measure of participant demand or selling.
- **Transaction version 1** now appears on chain; RPC calls need `maxSupportedTransactionVersion: 1`.
- **Failed transactions** were 69% of pump-program notifications in the 25-minute sample (430,367 of 620,441). The 15 Oct upstream dataset keeps 10.4M failed curve trades, which can price failed-transaction cost (not yet done).
- **Feed latency** (receipt minus block time, 1 s resolution): p50 1.8 s, p90 6.7 s, p99 10.1 s in normal operation; p50 up to 10.6 s near drops. Processing per notification: p50 8 µs, p99 92 µs, so the delay is in the feed, not the code.
- **Transport exceptions.** `AttributeError: 'NoneType' object has no attribute 'resume_reading'` is a known defect of the legacy asyncio SSL layer (CPython bpo-36098), raised during teardown after a connection is lost; it does not lose data by itself. Python ≥3.11 replaced that layer. The data loss comes from the server-side drops (`1002 invalid status code`), about one every 4 minutes here.
- **PublicNode** delivered nothing from Don's Mac (1,403 inactivity timeouts) and is unreachable from Claude's workspace; it contributes no coverage.

## Referee reviews
| Date | Referee | Scope | Outcome |
|---|---|---|---|
| 28 Nov 2026 | ChatGPT (external, fresh) | BRIEF v1.0 + LEDGER | Six corrections accepted into BRIEF v1.1. Did not inspect code, data or backtests. |

## Assumptions in force
- A1: the curve quotes our trades from the recorded virtual reserves; our position's own impact is modelled by shifting the recorded state by our trade (exact for constant product; approximate on Mayhem coins, whose k changes on agent trades).
- A2: 0.001 SOL per transaction covers base + priority fee; failed-transaction cost is not modelled yet.
- A3: tokens that graduate during a hold are valued at their last curve state (48 of 700 RC01 entries).

## Open questions
- Q1: Answered by L12 (54.4%). New Q1: which factor causes the Mac's 10 s median lag — test one change at a time (endpoint set, connections, Python version, network).
- Q2: Are the drops caused by client backlog (server closes slow consumers) or by the endpoint? Lag rises before most drops; not proven.
- Q3: 1,908 SOL-quoted launches before 20:00 on 15 Oct have no curve trades in the dev table: confirm they had no landed trades.
- Q4: Power: at the RC01 paired SD (~0.35 SOL), detecting +0.01 SOL/entry needs ~12 test days (~60 days total at 60/20/20); +0.025 needs ~2 test days. Day clustering will raise this.

## Data unavailable / pending
- Multi-day recent data: **none usable yet.** Don's recorder data fails the completeness gate (L12). RC01's prospective test cannot start until a configuration passes `validate_blocks.py`.
- Don's Mac disk was 98% full (8.6 GB free) on 29 Nov; the recorder uses about 15 MB per hour.
- PumpPortal trade feed: metered, not free.
