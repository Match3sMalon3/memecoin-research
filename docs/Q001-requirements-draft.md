# Q001: requirements for registration (draft, 10 Dec 2026)

Q001 is not registered yet. It waits for Q000-C1 to pass and for enough passing days. These requirements were
agreed with Don on 10 Dec 2026 and go into Q001's spec and `cycle.json` at registration. The harness enforces
the three controls for every empirical cycle (`decision_rule.controls`); the sealed weeks need Don to set
Holdout = yes on the Q001 queue row.

## 1. Positive control: a planted edge must be found
Before the real run, the unchanged pipeline runs on the real recording with synthetic wallets added. The synthetic
wallets copy the entry times, stakes and position counts of real clean, human-speed wallets, but their payout
multiples are drawn with a known edge equal to the smallest edge worth acting on (fixed at registration from the
RC06-A variance). Result key `controls.planted_recovered`: share of planted wallets the pipeline flags. Threshold
fixed at registration (for example at least 0.9). This also states the test's power at that effect size: if the
pipeline cannot find an edge we would trade on, a null result means nothing.

## 2. Negative control: shuffled data must look like chance
Payout multiples are shuffled among positions taken on the same day in the same stake decile (the null of
Gatto, SSRN 7676458), which keeps market conditions and stake size and breaks any link between wallet and result.
Result key `controls.null_hit_rate`: share of wallets the pipeline flags on shuffled data. Chance alone gives the
nominal rate (5%); threshold for example at most 7.5%.

## 3. Cross-check: profit computed two independent ways must agree
Route A: each wallet's net SOL from the recorded trade events, plus fees and tips from its transactions.
Route B: the wallet's SOL balance change across the same transactions (`getTransaction`, pre and post balances),
which includes every cost, failed attempts included, without decoding any event.
Run on a random sample of at least 200 wallets. Result key `controls.route_gap`: relative gap between the routes
on the sample's total. Threshold for example at most 0.01. A larger gap means a cost or trade is being missed.

## 4. Sealed final weeks
The last two passing weeks of Q000 data are fingerprinted (sha256 manifest) when Q001 is registered, not read by
any analysis before the code is frozen (`frozen_code` hash), and used once. Persistence is judged on them.

## Order of work at registration
1. Write the analysis code; hash it (`analysis_code`, `frozen_code`).
2. Register: cycle.json with the decision rule, the three controls and their thresholds; the sealed manifest.
3. Run the controls. If any fails, the cycle can only close as implementation defective.
4. Only then run the primary test on the development weeks, and once on the sealed weeks.
