# Research queue

**Owner: Don.** This file is the only source of "what next". Agents work the first `approved` row that has no closed cycle, and nothing else. Only Don changes this file, by editing it on the github.com website (rule in `harness/OWNER.json`, enforced by `harness/check.py`). Agents put ideas in `docs/PROPOSALS.md`.

Status: `approved` (do it, in this order) · `proposed` (Don is considering it) · `parked` (not now).
Evidence: `engineering` (infrastructure with a computed pass/fail) · `empirical` (data, verdict computed by rule) · `source` (analysis of a named practitioner or literature source) · `mathematical` (model or proof; must name the data that will test it; no more than two in a row).

| ID | Status | Evidence | BRIEF dep | Holdout | Item | Decision it informs |
|---|---|---|---|---|---|---|
| Q000 | approved | engineering | C | no | Recorder completeness gate on an always-on free host (D1). In order: (1) record everything Q001 needs: today the recorder drops failed transactions and stores no priority fees, tips or quote mint (D08), so add these or obtain them from the canonical-block backfill; (2) run recorder plus `backfill_blocks.py` v2 continuously on the host; (3) validate daily with `validate_blocks.py` v2. Gate (proposed numbers, Don may change them in this PR): each day ≥ 300 random blocks, random-slot event completeness lower 95% bound ≥ 99% after backfill, reconnect windows reported; recorder counted as fixed after 7 consecutive passing days. Validation continues daily afterwards and failing days are excluded, not repaired by hand. Needs Don: the free host account (Ledger Q7). | Gate 0 for everything else: whether multi-week recent data can be collected for free. Pass: data collection runs and Q001 is registered with its minimum duration. Fail after a bounded number of fixes: record "not accessible to us at free infrastructure" and return to D1. |
| Q001 | proposed | empirical | D/RD05 | no | Existence test over several weeks: do clean, non-ring, human-speed wallets stay net profitable from one period to the next after fees, tips and failed attempts? Repeats RC06-A (one day, gate failed) on Q000's data. Starts when Q000 passes and enough passing days exist; minimum duration fixed at registration from the RC06-A variance. | Whether there is accessible expertise to reverse-engineer at all. Supported: start RC06-B (skill decomposition). Disproved: branch D pauses under the BRIEF stop rule and the programme turns to what the persistent winners have that we lack. |
| Q002 | proposed | empirical | D (blind replay trainer) | no | Blind replay trainer: Don decides enter / hold / exit / abstain on unseen 15 Oct replays shown at information-mode delay; scored against the frozen RC01 rule and random entry on the same coins, costs included. Number of replays and pass mark fixed before the first session. | Whether human judgement adds anything over rules on identical information. Supported: record Don's stated reasons per decision as the expertise source for extraction. Disproved: the human-skill branch needs an outside expert's decisions, not Don's. |

## Decisions
- **D1 (decided by Don, 2 Dec 2026): forward-only recording on a free always-on host.** Reason given: recent-regime data is more relevant than archives. Consequence: Q001 waits for Q000 plus several weeks of passing days.
- **D2 (open). Where HOLDOUT-1 is stored.** At present the seal is a rule in the Ledger. It becomes physical only if the holdout sits somewhere the research sessions' tokens cannot read.
- **D3 (open). CE-01 and CE-02:** queue or park.

## Carried over from before the harness (not checked by it)
- CE-01 (practitioner transcript analysis) and CE-02 (literature review, paused on source access) were authorised in `COURSE-CORRECTION-20261202.md`.
- GT-13 suspended. Backlog items BL1–BL5, SG-H3/H4, EGT-P2, N2/N3 remain in the Ledger; none is approved here.
