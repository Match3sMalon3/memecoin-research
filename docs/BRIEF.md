# Memecoin edge research — BRIEF (v1.1, 28 Nov 2026)

Single source of truth. Every work session starts by reading this Brief and the Ledger (`claude/memecoin-LEDGER.md`). Changes to this Brief are deliberate decisions by Don, not drift.

**Change log**
- v1.0 (28 Nov): framework reset.
- v1.1 (28 Nov): first hostile referee review (external, ChatGPT) applied. Six-verdict taxonomy; statistical null for leakage; wider fragility tests; data target vs sufficiency; scoped stop rule; bounded theory rule; sell-absorption coefficient defined.

## 1. Objective
**Master conjecture:** there is a repeatable, observable decision advantage in pump.fun's bonding-curve phase that stays profitable after fees, price impact, failed transactions and the execution delay we can actually achieve.

- The unknown is a **decision policy** (enter / hold / exit / abstain), not a price forecast.
- The game, in Don's words: sell at a profit without being the last one holding the bag.
- The trading app is the compressed output of verified findings, never the starting point.

## 2. Operating rules
1. **One hypothesis per cycle,** pre-registered before results are seen: hypothesis, data, comparison, primary endpoint, at most 3 variants, budget.
2. **Every result gets one of six verdicts** in the Ledger, always with its scope (data, period, delay, cost assumptions):
   - supported within scope
   - disproved within scope
   - inconclusive
   - implementation defective
   - data unavailable
   - not accessible to us (profitable only under conditions we cannot demonstrate achieving)
3. **Dead ends are not retried** without a written new reason in the Ledger.
4. **Barrier checks run before anyone reads a result** (section 4). A failed check means a defective implementation, not a finding.
5. **No self-certification.** Surprising or positive results go to a hostile referee: a fresh session (another Claude instance or ChatGPT) given only the spec, code and output, told to break it. Referee reviews are logged in the Ledger.
6. **No threshold-tuning to pass.** If a test fails, diagnose the mechanism; a new variant needs a reason, not a better number.
7. **Scope guard.** Work only on items in the dependency graph (section 5). New ideas go to the parking lot (section 8).
8. **Free and existing tools first.** No paid data, no live trading, no real money without an explicit decision by Don.
9. **Short work units.** Long analyses run as fresh, briefed sub-tasks that write a short report, not as one ever-growing chat.
10. **Bounded theory.** When a result is unexpected, first rule out engineering causes (data, execution, implementation). If those are excluded, a bounded theoretical investigation (a model, toy market or literature check) is allowed, with one budget and one goal: produce a new falsifiable proposition for the next cycle.

## 3. Axioms (verified facts the work rests on)
| Fact | How verified |
|---|---|
| Curve fees: 0.95% protocol + 0.30% creator per side (1.25%) | Decoded live trades + pump.fun's official IDL |
| Curve pricing: constant product on virtual reserves | Fill model matched 46,412 real buys exactly (ratio 1.0000) |
| Trade event layout | Matches official IDL field order |
| Free public feed delay | About 4s after the block (too slow for live bot execution) |
| Same-block placement needs private order flow | Assumption, not verified: as far as known, no public mempool on Solana. Flag if contradicted. |

**Data sources and known defects:**
- Slinky21 corpus (Jun–Jul 2026): missing buys (sells 11.3M vs buys 4.0M SOL), partial coverage. Wallet-level studies only, with clean-record filter.
- pumpdatafun sample (15 Oct 2026): complete for one day, with block and in-block order. Development data only.
- Don's recorder (`pump_recorder.py`, free public endpoints): prospective data. Coverage must be audited with `check_coverage.py` before use.

## 4. Barrier checks (must pass before results are read)
1. **Temporal integrity:** fills strictly after the signal by block and in-block order, never by whole-second timestamp. Any signal that needs an observation window (e.g. sell absorption) can only act after that window closes, plus execution delay.
2. **Zero-move round trip:** buying then selling with no price change returns stake minus fees exactly.
3. **Leakage test:** run the strategy on many time-shuffled versions of the price paths to build a null distribution. The real result must sit beyond a pre-set percentile of that null (e.g. 95th); a result that the shuffled data reproduces is treated as leakage or noise. Individual shuffled runs may profit by chance.
4. **Random-entry baseline:** the same exits with random entries in the same age window.
5. **Dataset balance:** recorded buy and sell SOL per token consistent with curve mechanics.
6. **Fragility:** every headline number is reported alongside the result with the top 3 trades, top 1% and top 5% of trades removed, and with each day left out in turn.
7. **Universe integrity:** dead and failed tokens included; exclusions listed with reasons.
8. **Search record:** every variant tried is listed, not just the winner.

## 5. Dependency graph
- **Master conjecture** depends on all of:
  - **A. Exit skill** (the bag-holding game). Priority now.
    - RD08: adaptive exits beat fixed take-profit/stop/time rules on identical entries.
    - RD04: sell absorption (defined in section 6).
    - RD03: slowing new-buyer capital precedes reversals.
    - RD02: early-holder inventory and unrealised profit predicts selling pressure.
  - **B. Entry/selection.**
    - RD01: independent buyer capital beats raw volume.
    - RD06: narrative/name/theme predicts follow-on demand.
  - **C. Execution feasibility:** achievable delay, costs, failed transactions at our infrastructure level.
  - **D. Human skill branch:** RD05 (transferable patterns in winners) and the blind replay trainer (does Don beat the rules on unseen replays?).
- A sub-result never counts as proof of the master conjecture. Exit skill with losing entries is a partial result, recorded as such.

## 6. Current cycle: RC01 — exit isolation with sell absorption
- **Conjecture:** an exit that fires when sell absorption weakens improves net proceeds versus fixed exits on identical entries. This is also the causal test of L09 (does cutting losses itself create the advantage?), because only the exit changes.
- **Sell-absorption coefficient.** Let V be the executable value of selling our whole position (curve price impact and fees included).
  - For a qualifying sale at time t: A(Δ) = (V(t+Δ) − V(t)) / (V(t⁻) − V(t)), where V(t⁻) is the value just before the sale and V(t) just after.
  - Below 0: still deteriorating. 0: no recovery. 0.5: half recovered. 1: fully recovered. Above 1: more than recovered.
  - A sale qualifies only if it lowers V by at least a minimum fraction, so that tiny sales can't produce unstable ratios.
  - A(Δ) is known only at t+Δ, so the exit can act no earlier than t+Δ plus execution delay.
  - Δ is measured in blocks.
- **Parameters** (Δ, minimum qualifying drop, exit threshold) are set on the 15 Oct development data only, then locked before any recorder data is opened.
- **Entries:** one simple, pre-set rule using only information visible at the time; identical for all exits.
- **Exits compared (3):** fixed holding period; best stop/take-profit/time rule from the earlier backtest; sell-absorption exit. Same maximum hold.
- **Primary endpoint:** paired difference in net SOL per entry versus the fixed-hold exit.
- **Secondary:** full round-trip net per entry, drawdown, failed-transaction cost, fragility set (section 4).
- **Delay:** 1 block and 4 blocks (good bot / good terminal). Same-block results may be reported only as a labelled hypothetical upper bound.
- **Data:** develop on 15 Oct; validate and test on recorder data, chronological 60/20/20, uncertainty resampled by day.
  - About 10 clean days is the initial collection target, not proof of sufficiency. Before testing, check how many days are needed to detect a pre-set minimum useful effect; collect more if needed.
- **Acceptance:** positive paired difference with a positive lower confidence bound on the untouched test days. Exit skill alone is a partial result; the full policy must also be net positive to count as an edge candidate.
- **Budget:** one data audit, one replay dataset, one hypothesis, 3 exit variants. No paid data.

## 7. Decision gates
1. RC01 exit result (exit skill: yes/no).
2. Full round trip net positive on untouched days.
3. Prospective paper trading on live data, decisions logged before outcomes.
4. Tiny real-money test, only by explicit decision.

**Stop rule (scoped):** if the exit-skill and selection strategy families tested so far both fail on at least two weeks of clean data at achievable delay, those families are recorded as disproved under the tested conditions, and work pauses. Restarting needs a materially new hypothesis, data source or execution capability written into the Ledger. This does not claim no accessible advantage exists.

## 8. Parking lot (not now)
- Agent-based toy markets (T02–T06): allowed only under rule 10.
- KOL video analysis via Gemini.
- Selling analytics as a product.
- Literature cited by the external review (Kamat 2607.02795 and 2606.08232, Marino 2602.14860, SOLMEMES, "Catching the Rug" 2608.20271): not yet read or verified; check before relying on any of it.
