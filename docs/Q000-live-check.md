# Q000 deployment check

Engineering diagnostics only. Q000-C1 remains open. Its six registered hashes,
decision rule and sampling thresholds are unchanged. No research holdout data
or financial outcomes are involved.

## Plan recorded before the new test window

On 17 December 2026 reserve 18:30–19:00 UTC for one run of the original v3
validator on a separate test directory. Use its window mode and default 300
random produced blocks, up to 60 reconnect blocks, 0.99 lower bound and 300
minimum. Check liveness, disk, indexed minutes and backlog during collection.
Give recovery time to settle. Do not use validation draws to choose repairs.
Freeze the recovery files for this test before sampling and report the outcome
even if it fails. Earlier troubleshooting, including a replay of 48 known
blocks, is development work. No partial recording qualifies as a UTC day.

## Outcome of the reserved check

The original validator ran once on the window above. Its report was written
on 18 December at 04:46:31 UTC. The input file hashes were checked again
afterward. This was an engineering test on a separate, incomplete day. It
contributes **zero days** to Q000-C1.

The reference endpoint returned 8,435 produced slots in the receipt-derived
range. A second endpoint reproduced that frame and the random draw. The
first block time preceded the window by 27 seconds and the last by four
seconds. This difference matters for reconstructing what was knowable live.

| Kind | Live matches | Recovered matches | Combined / reference | Lower 95% endpoint | Extra rows |
|---|---:|---:|---:|---:|---:|
| Curve | 4,113 | 503 | 4,616 / 4,616 | 1.0000 | 16 |
| PumpSwap | 11,851 | 780 | 12,631 / 12,631 | 1.0000 | 0 |
| Failed transactions | 33,444 | 5,824 | 39,268 / 39,268 | 1.0000 | 20 |

The reference check read all 300 random blocks. It also found 1,070 of
1,070 curve trades, 2,699 of 2,699 PumpSwap trades and 8,896 of 8,896
failures in 60 reconnect blocks. There were 201 logged reconnects across
the subscriptions. The reconnect sample can overlap the random sample.
Do not add their counts.

The live, recovery and excess columns come from a separate **post-score**
comparison of the same random blocks with PublicNode. All 300 were readable.
Per-kind reference counts and matches agreed for every block. The comparison
also found all 38 creations, one migration and one pool creation in those
blocks. It found no differences in the checked normalized payloads of
matched events. The validator and recovery both depend on the same IDLs.

Recovery supplied 7,107 of 56,515 gated matches. In 25 sampled blocks there
was already some live data and no truncation marker. These blocks still
needed 4,107 of those matches. This explains why just fetching empty or
truncated slots leaves gaps. The earlier development replay of 48 known
blocks had identified the same mechanism. Replaying those blocks does not
constitute a separate test of the new selection rule.

The gate measures recall. The extra 36 rows across 34 blocks can coexist
with a perfect score. The whole-block bootstrap also has no observed misses
to resample here. Its endpoint of 1.0 does not bound future outage risk.
The 30-minute result is insufficient for a decision about days, weeks,
wallet returns or a trade.

For traceability, the SHA-256 of the input checksum list was
`281b76f786cef43c086c69ddbf9a71604b4f5652f2f396c0a7cf688a74541fd2`.
The original window JSON had SHA-256
`973ec00ba86db10c9477f8c92ade1293d26c7bde1a1cd9703af765330cf660e7`.
These identify local evidence. A reviewer needs access to the underlying
recording to reproduce the two-direction comparison. No recording is
distributed here. The deployed collector additionally warms its cache from
recent sealed minutes, checks feed responses and preserves interrupted
members across restarts. Those paths have separate offline tests.

## Access to assets and transaction costs

These probes used a different ten-minute development recording on 17
December. They are independent of daily eligibility. See
[operations](Q000-operations.md) for the commands and limitations.

* Of 124,796 PumpSwap trade rows, only 17,764 had a creation record for
  their pool in those files. Sixteen batched requests identified both
  mints for all 1,587 traded pools. All 30 available creation pairs agreed
  with the corresponding accounts. There were 198 distinct quote mints.
  Pool identities alone do not make amounts in different assets comparable.
* The fee probe selected 60 distinct signatures per kind by hash. Treat the
  three strata separately because a transaction can touch both programs.
  On successive attempts, 58, 55 and 60 of the 60 curve lookups returned
  usable evidence. All PumpSwap and failed-transaction lookups were usable
  in these runs. Missing costs cannot be set to zero.
* On the complete retrieval with the history check, a single recorded user
  matched the payer for 34 of 60 curve transactions and 54 of 60 PumpSwap
  transactions. On every sampled failure the payer's lamport debit equaled
  the fee. The two conditional priority-fee calculations agreed on all
  39 curve, 46 PumpSwap and 25 failed transactions where both applied.
  A transfer to a listed tip account occurred in seven curve and five
  PumpSwap transactions. Absence of such a transfer does not rule out tips.
* A single 1,000-signature page starting before the latest sampled signature
  did not reach the target in 23 curve, two PumpSwap and 41 failed payer
  lookups. One curve target had no later anchor. A wallet scan needs
  pagination, explicit missingness and an independently checked stopping
  rule. The recorder retains the slot and signature for direct lookup.

The repeated sample has SHA-256
`d85b6c296427de490c7c47c1080182d36246b1665b48f9d4d0dc8c167bd2b033`
under the current `q000-cost-v1` selection and fingerprint procedure. The
first run predates the fingerprint field and used the same selection
function and files. No wallet ranking or net return was calculated.
