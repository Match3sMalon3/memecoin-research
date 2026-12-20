# Q000 deployment check

Engineering diagnostics only. Q000-C1 remains open. Its six registered hashes,
decision rule and sampling thresholds are unchanged. The dates overlap the
research holdout. The checks concern capture, transaction identity, order
and fee evidence. They do not examine subsequent prices, wallet rankings
or trading returns.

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

### Same pilot, different archive

After the score, a private transport diagnostic streamed the same 300
random blocks from [Old Faithful](https://docs.old-faithful.net/).
It checked the embedded object digests and decoded the native transaction
envelopes and status metadata. The 373,283,633 bytes of block data
contained 159,468 transactions. The per-block reference counts and
matches agreed on all three kinds for all 300 blocks. The archive also
reproduced 16 excess curve rows and 20 excess failed rows. No extra draw
was made. This comparison used the same event definitions and compared
failures by signature, without interpreting the binary error codes.
The source and serialization differ, but a shared decoder error could
still survive this check. The private inputs are necessary to repeat it.

### Units and field availability

A separate field check read all 30 indexed **live** minutes in the
pilot window. The counts below cover that window, while the block
comparison above covers its random stratum.

* In 18,830 of 119,600 curve rows the quote mint was neither the default
  public key nor wrapped SOL. Each of those rows had a zero SOL amount
  and a positive quote amount. The recorded quote mint and quote amount
  were present on every curve row. Keep amounts in their original units.
* Of 325,088 PumpSwap rows, 109,259 had a negative virtual quote reserve
  adjustment. Keep the sign. Pump's [reserve accounting note](https://github.com/pump-fun/pump-public-docs/blob/main/docs/VIRTUAL_QUOTE_RESERVES_FEE_ADJUSTMENT.md)
  explains how fees retained in the vault affect effective reserves.
* The log-derived program hint was unknown in 800,682 of 927,338 failed
  rows. A subscription can match a [program mention](https://solana.com/developers/docs/rpc/websocket/logssubscribe)
  even if no venue instruction name is visible. Keep the transaction
  identity and reconcile the fee separately.

### What the 300 pilot blocks can tell a replay

A follow-up native read used the same pilot sample. Within each slot,
group distinct transactions by curve mint or PumpSwap pool. Compare
their finalized positions with the first local receipt of a matching
event in that group. A recovery record has no live time.

| Market | All pairs | Strict agreement | Reversed | Same millisecond | Untimed |
|---|---:|---:|---:|---:|---:|
| Curve | 4,259 | 3,745 | 3 | 162 | 349 |
| PumpSwap | 33,104 | 27,034 | 30 | 368 | 5,672 |

Only 30,812 of 37,363 pairs had two distinct live timestamps. The
33 reversals apply to that subset. Transactions can contribute to
many pairs, and a busy pool can dominate the counts. A historical
replay needs to keep both transaction position and observation time.

For those pilot blocks, a separate Solana mainnet read agreed with
the native archive on all the timing, pair-order and fee category
totals. Of 17,247 reference trades, 12,308 had a receipt in the first
five seconds from the reported block time, 2,799 more after five and
through 15 seconds, and 857 more after 15 and through 60 seconds.
The remaining 1,283 came from recovery. Revealing the entire ledger
after a fixed five-second delay would have made 4,939 trades visible
earlier than the recorder's evidence supports. Block times are
estimates, and these observations concern only this pilot.

Each of the 39,268 failed transactions had a nonzero fee and an equal
debit to its fee payer. The status records showed a venue invocation
in 5,194 cases. Another 7,598 declared a direct venue instruction
without a recorded invocation. The other 26,476 listed at least one
venue address without either form of evidence. No log truncation or
missing inner-instruction or log flag was observed on these failures.
An early failure in a router could prevent a call. Even a recorded
invocation can be unrelated to a buy or sell. Preserve the fees without
assigning all of them to a particular strategy. These are post-score
diagnostics and have no effect on completeness.

### Where the extra rows came from

In a subsequent diagnostic, both endpoints lacked the reported signatures
in the corresponding finalized blocks. All 36 excess records came from
live notifications. None came from recovery. A finalized transaction
lookup located one of the 16 curve signatures at a different slot. The
remaining 15 curve and 20 failure lookups were unresolved.

For a separate availability check, pair each flagged signature with a
different known match of the same kind in the same slot. With
[`searchTransactionHistory`](https://solana.com/docs/rpc/http/getsignaturestatuses)
enabled, PublicNode placed all 36 controls in the expected slot. It placed
one flagged curve signature elsewhere and returned null for the other
35. The mainnet status requests were unavailable for all 72 signatures.
Null results do not establish a particular cause. Preserve live receipt
times, but require finalized evidence before assigning a transaction,
fee or outcome. Counting every live failure as a fee would be unsafe.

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
* In a paired fourth retrieval, direct lookups returned 59 curve, 55
  PumpSwap and 60 failed receipts. A second endpoint returned all 60
  per kind in 177 finalized blocks, including the six direct misses.
  All 174 paired comparisons agreed on signatures, slot, account keys,
  outcome, fee, balance fields and the checked priority and tip evidence.
  This demonstrates a fallback on these files. It does not establish
  complete historical coverage, owner attribution or the economics of
  a routed transaction.

The repeated sample has SHA-256
`d85b6c296427de490c7c47c1080182d36246b1665b48f9d4d0dc8c167bd2b033`
under the current `q000-cost-v1` selection and fingerprint procedure. The
first run predates the fingerprint field and used the same selection
function and files. No wallet ranking or net return was calculated.

### Pagination and priority fees

Another run used that exact sample, allowing up to five pages of 1,000
signatures per address. Counts for page one and the cumulative figures
below are from this same run. Three direct curve lookups were unavailable
and never entered the history check. Of the other 57, one had no later
signature to use as a starting point.

| Kind | Direct receipts | Payer page one | Payer within five | Still at page limit |
|---|---:|---:|---:|---:|
| Curve | 57 / 60 | 35 | 39 | 17 |
| PumpSwap | 60 / 60 | 58 | 60 | 0 |
| Failed | 60 / 60 | 19 | 49 | 11 |

The run used 382 requests, including history checks for 140 addresses.
The priority fee agreed with the conditional fee residual on every
verified receipt in this run. The updated check reads the fee in the v1
transaction configuration. The respective strata included 20, 14 and 35
v1 receipts. Thirty failures first appeared on later pages. Stopping
after the first page would undercount failed attempts even in this short
recording. The page limit still leaves known transactions unresolved.

Reading the same sample by slot and signature from Old Faithful gave
60 usable receipts for each kind across 177 blocks. The 226,647,577
bytes of archive data included all 11 failures beyond the five-page
limit. For all 60 failed transactions the payer's debit equaled the
network fee. All 60 priority fee cross-checks in each stratum agreed,
including 21 curve, 14 PumpSwap and 35 failed v1 transactions. The
reader used the presence of an error in the archived status. It did
not compare error codes. Finding costs for known signatures leaves
open how to identify all attempts by a particular trader.

## First full-day transport interruption

On 19 December the 02:30 UTC run froze all 1,440 receipt minutes for
18 December. The registered reader exited at `getBlocks` before it drew
the random slots or produced any score. A direct request for the indexed
range timed out on the Solana mainnet endpoint. PublicNode returned
397,303 entries. Smaller, inclusive mainnet requests also succeeded.

The retry uses the original frozen inventory, log and recovery files.
Its inventory SHA-256 is
`54995594450a2219e140d5aff3f9cfecea8b2a44b7f79a6f5041a28521959540`.
The wrapper now uses the reference reader's endpoint option, with the
two providers' roles reversed for the full-day check. The corroborating
provider checks the count, seeded sample and boundary times in smaller
requests. Both recovery and the registered reader now use PublicNode.
Verify actual block contents at the other endpoint separately. This
transport change does not alter the collector version or a registered
file. The interrupted attempt contributes no score.

The 07:49 UTC retry revealed a separate retention constraint. At 08:03
the reader's first available slot was only about 19,000 slots before
the first indexed slot. Both file scans could not be completed within
that margin. Before any sampling, the operator preserved the entire
finalized range and stopped just the validation job. At that point it
was still scanning the 03:48 UTC member. The process had read about
1.47 GB, less than the 7.37 GB of day files needed for its first pass.
No report existed. Capture continued on the same process.

The preserved list contains 397,303 produced slots and has SHA-256
`ace246ef3f43644f7fdab2936e28f00fb037cfbf84b333205fa49eb0c97c9323`.
The unmodified reader retrieved that list and a full block at the
lower edge in a transport check. At 08:12 UTC validation resumed with
the original inventory, this PublicNode list, and archival mainnet
block reads. The wrapper requires agreement on the entire slot list
before admission. See [the delayed-run procedure](Q000-operations.md#when-the-block-retention-window-is-too-short).

There are two ranges. The minute indexes include feed observations before
deduplication and decoding. Their range starts at slot 482797714. The
registered `slot_clock` instead starts at the first slot represented by a
stored row with a receipt time inside the UTC day, slot 482797727. Both
end at 483195111. The first 13 produced slots are outside the registered
draw. The sample population is therefore **397,290** produced slots.
For each list, pack the ascending slots as unsigned 64-bit little-endian
integers before hashing. These digests identify the lists independently
of the saved JSON format.

| Range | Produced slots | SHA-256 |
|---|---:|---|
| Feed witnesses | 397,303 | `0482c3c1c04e61271bb0c5390c8e5a97aa54d5da4d42067636c512fc7f97e893` |
| Recorded rows | 397,290 | `6743555f9ea9f7b6ba49e3dac99899984d3fe95afbde9dd29336c7ea818f256a` |

## Verified daily checks

### 18 December 2026 UTC

**Day 1 of 7 passed.** At 10:36:12 UTC on 19 December the registered
validator wrote its one score. At 11:26:43 UTC the wrapper verified
that report against the independent list of all 397,290 produced slots
in the sampled range. Both sources agreed on this range. Its first
and last block times were four seconds before the start and one second
before the end of the UTC day. All 1,440 minutes were sealed. The
snapshot included recovery through 02:09 UTC on the following day.

| Kind | Random block matches / reference | Lower 95% endpoint | Reconnect matches / reference |
|---|---:|---:|---:|
| Curve | 3,965 / 3,965 | 100.0000% | 932 / 932 |
| PumpSwap | 12,343 / 12,343 | 100.0000% | 2,645 / 2,645 |
| Failed transactions | 28,228 / 28,248 | 99.8694% | 7,469 / 7,469 |

The 300 original random blocks were readable. Seven contained 1, 2,
3, 3, 3, 3 and 5 missing failures respectively, sorted by count.
All 20 misses remain in the report. The 60 reconnect blocks are a
separate diagnostic. The 4,523 reconnect messages cover individual
sockets and do not imply 4,523 simultaneous outages. A lower endpoint
of 100% reflects zero observed misses in that stratum. It does not
guarantee all trades were recorded across the full day.

The report SHA-256 is
`aa74deafb0f60604943785a925db3f138a8973331ab1be12c8e906b7b9356ef9`.
The verified audit SHA-256 is
`ad8388fa8ad9b6ac22173b82bc11056a1a4ec7905a4f75fb3d9894508678bc57`.
The startup fragment on 17 December remains excluded. A seven-day
pass is possible no earlier than the check of 24 December on 25 December.

A separate integer-weight calculation reproduced the registered interval
endpoints and decision for all three kinds. The archived ledger contained
2,347 original batch receipts, including 77 with no new rows. For the
full day, all 59,750 distinct slots marked for truncated logs occurred
in those receipts. Of those slots, 20,055 received additional rows.
This says that each flagged slot was checked, without attributing a
specific repair to a particular log. Some truncation occurred in 1,439
of 1,440 minutes. That includes all 164 minutes with an unknown event
identifier. The co-occurrence alone does not explain the 168 unknowns.

### The 20 missing failures

After scoring, a diagnostic used the seven affected blocks and the
original frozen inventory. None of the 20 missing signatures occurred
anywhere in the 3,799 input members, including adjacent minutes. Each
of these blocks had a slot witness on both programs and no truncation
marker. None had been selected for recovery.

In these blocks all 488 failures delivered live had an instruction error
and execution logs. All 20 absent failures had the account-loading error
`MaxLoadedAccountsDataSizeExceeded`, zero compute units, null logs and
null inner instructions. In all 508 cases, a positive fee equaled the
fee payer's balance decrease.

[Solana's transaction pipeline](https://solana.com/developers/docs/core/transactions/transaction-pipeline)
can charge a fee before account loading fails. In Agave, a
[fee-only result lacks execution details](https://github.com/anza-xyz/agave/blob/master/svm/src/transaction_processing_result.rs#L77-L88)
and the [log collector requires them](https://github.com/anza-xyz/agave/blob/master/runtime/src/bank.rs#L4061-L4108).
This is a structural limit of log-based observation. A continuous
subscription cannot prove a complete fee history. The seven blocks
were selected for having a deficit. Do not extrapolate their failure
mix to a full day or assign the costs to a particular strategy.

An additional read of **all 300** original random blocks, using the same
mainnet source as the registered full-block reads, gave this breakdown.
The 28,248 payer debits all equaled the respective positive network fees.

| Failure in the finalized block | Live | Recovery only | Absent | Total |
|---|---:|---:|---:|---:|
| Instruction error with execution logs | 27,933 | 289 | 0 | 28,222 |
| Account data limit, zero compute and null execution records | 0 | 6 | 20 | 26 |

Thus the existing checks recovered 6 of 26 in the second row. The overall
failure match rate was 99.93%. The small subgroup has a different
observation mechanism. Reconcile charged failures against an additional
source before using the data for economics. No repair used this sample.

### Rechecking the original sample

The first PublicNode reread agreed on 283 of 300 random blocks. The
other 17 were unavailable. An additional check split the same draw
at the boundary of archive epochs 1117 and 1118. It used Old Faithful
for all 145 earlier blocks and PublicNode for all 155 later blocks.
All 300 agreed on matches and reference counts. The two sources
share event definitions with the validator. PublicNode also supplied
recovery. Neither step replaced a slot in the draw.

After both epochs became available, a read of all 300 original
blocks from [Old Faithful](https://docs.old-faithful.net/references/of1-files)
reproduced the per-block counts and the first-receipt totals below.
The archive supplied a separate copy of the finalized transactions.
The same decoding rules remain a shared source of possible error.

Across those 300 blocks the recorder had 52 excess live rows, comprising
22 curve trades, two PumpSwap trades and 28 failures. Each signature
was absent from its corresponding finalized slot. There were five
unrecognized inner event markers with zero bytes after the prefix.
Each occurred in a transaction that also had a recognized trade. This
does not explain every unknown marker in the live logs.

| Matched trades by first receipt relative to block time | Curve | PumpSwap | Total |
|---|---:|---:|---:|
| 0 through 5 seconds | 3,667 | 11,478 | 15,145 |
| Over 5 through 15 seconds | 223 | 716 | 939 |
| Over 15 through 60 seconds | 42 | 43 | 85 |
| Recovery only | 33 | 106 | 139 |

The fraction observed within five seconds was 92.9% in the day sample
and 71.4% in the short pilot. These samples have different coverage
and operating conditions. Preserve actual receipt times and the
recovery flag in any replay. Block times are estimates to whole seconds.
They cannot determine execution times.

### Checking for credit from a different slot

A post-score reconstruction used the archived log prefix, 112,992
clock observations sampled at the original frequency and the preserved
population of 397,290 produced slots. The 4,523 reconnections yielded
93,447 distinct eligible slots for the separate diagnostic. Reapplying
the original seeds reproduced the 300 random slots and selected 60
reconnect slots with no overlap. The resulting reconnect summary
agreed exactly with the original.

The full-block provider in this check was Solana mainnet, also used
in the original delayed run. All 360 blocks were readable on the
first attempt. Matching strictly in each slot, with multiplicity,
gave the same counts for each kind in both samples. No match depended
on credit from another selected slot on this day. This comparison
tests the counting method. The transport comparison above used
separate providers.

The 52 excess live rows represented 51 signatures. For each, pick one
unused live match from the same slot and event kind, ordering eligible
matches by the SHA-256 of the excess signature followed by the candidate
signature. Query the status history at both providers and read direct
finalized mainnet receipts. Check any newly identified slot against
its full block.

All 51 comparisons had direct receipts in the recorded slot with the
expected status. One excess curve signature succeeded in an earlier
slot. Its finalized events did not reproduce all the observed event
identities. Four excess failure signatures also appeared in other
live slots. No direct receipt was available for them or the other
46 unresolved signatures. An unavailable receipt cannot establish
that a transaction never landed. The comparison group was selected
from known matches and does not estimate the rate of such problems.

### Discovering the missing charges

Starting with later live trade signatures, 14 pages of program history
found all 508 finalized failures in the seven deficit blocks, including
all 20 missing from the recording. There were 311 curve references,
206 PumpSwap references and nine shared between the two. The history
union contained no additional failures. Direct transaction lookups
confirmed the slot, error category, fee payer and matching positive
fee debit for all 20. The [read-only check](Q000-operations.md#check-discovery-of-missed-fees)
uses the same mainnet endpoint for histories, blocks and direct receipts.
It tests whether these charges can be located once a gap is known.
The test does not establish discovery of every failure on an unseen day.

### 19 December 2026 UTC

**Day 2 of 7 passed.** The regular service froze all 1,440 receipt
minutes and recovery through 02:09 UTC on 20 December. PublicNode
supplied the slot list and the full blocks for the registered reader.
The validator issued one score at 04:51:38 UTC. At 05:11:17 UTC the
wrapper confirmed that the mainnet endpoint reproduced the count of
398,621 produced slots and the same 300 random slots. The two boundary
block times were each one second before the respective UTC midnight.
The score digest was unchanged between issuance and verification.

| Kind | Random block matches / reference | Lower 95% endpoint | Reconnect matches / reference |
|---|---:|---:|---:|
| Curve | 3,740 / 3,740 | 100.0000% | 840 / 840 |
| PumpSwap | 11,695 / 11,695 | 100.0000% | 2,608 / 2,608 |
| Failed transactions | 23,637 / 23,638 | 99.9863% | 6,225 / 6,225 |

All 300 random and 60 reconnect blocks were readable. One random
block lacked one failed transaction. The 3,546 reconnections count
individual sockets. Only the random sample determines acceptance.
A separate calculation from integer block weights reproduced the
decision and both endpoints for each event kind over 2,000 draws.
The source files, indexes, recovery receipts, log prefix and report
passed the offline verification on the host.

The frozen recovery ledger had 4,331 cumulative batch receipts,
including 155 with no additional rows. All 54,956 distinct slots
flagged for truncated logs this day occurred in those receipts.
Recovery added rows in 18,492 of the flagged slots. This establishes
that the slots were checked, without attributing an individual row
to a specific truncated log. All 120 minutes containing the 129
unrecognized event markers also had at least one truncation.

The report SHA-256 is
`e474e857308f36677439f35066de0d3e2a4f22f6813effd1f989f48e1ceec71a`.
The verified audit SHA-256 is
`7702f2b1bcc78bdf801c45ea1c5a8255247b68f8e3595d61d708689ab4b627e0`.

### Which of those trades could a reader see?

An independent mainnet reread of the same 300 blocks agreed with
the original per-block counts for all three kinds. It used the
verified host inventory and checked matches in the same slot.
There were 31 additional live observations absent from their
corresponding finalized slots, comprising 13 curve trades, one
PumpSwap trade and 17 failures. Recovery supplied 226 curve trades,
224 PumpSwap trades and 627 failures that had no live match.

Compare a reader using local receipt times with one that waits for
the next UTC minute boundary after each receipt. Both hypothetical
readers have zero additional processing delay. The cutoffs are
relative to estimated block time. A group is one curve mint or
one pool in a single slot. An exact group requires all trade
identities with the correct multiplicities and no extras.

| Cutoff | Trade matches at receipt | Trade matches at minute boundary | Exact groups at receipt | Exact groups at minute boundary |
|---|---:|---:|---:|---:|
| 5 seconds | 14,377 | 519 | 9,245 | 342 |
| 15 seconds | 14,850 | 3,111 | 9,528 | 1,959 |
| 60 seconds | 14,985 | 14,632 | 9,615 | 9,389 |

There were 15,435 finalized trades in 9,787 groups. No group was
excluded for clock problems. At five seconds the immediate reader
had 539 incomplete groups and three with extra trades. Ten further
groups appeared only in the live data. Of 2,986 groups with multiple
finalized trades, 2,787 were exact by receipt and 104 by minute
boundary at that cutoff. A later repair cannot establish real-time
visibility. Neither clock measures a user's actual screen or reaction.

All 23,638 sampled failures had a positive fee equal to the payer's
balance decrease. The sole missing failure had the account data
limit error, zero compute units, null logs and null inner instructions.
No other failure in the 300 blocks had that error. It remains a miss
in the original report.

The missing signature was absent from all 5,795 files in the
verified input inventory. The block had live evidence from both
programs, no truncation flag and no request for recovery. The
other 143 failures in that block all arrived live.

For that one block, the two program histories returned all 144
finalized failures in two pages, including the missing charge.
The curve history matched 108 and PumpSwap matched 36, with no
extra or conflicting records. A direct receipt confirmed the
charge and corresponding debit. The histories, direct receipt and
comparison block came from the same endpoint. The block was
chosen because its gap was already known.

## Separate observations on 19 December

These bounded diagnostics used a different machine, both public
providers and both program subscriptions at confirmed commitment.
The production recorder continued unchanged. Neither observation
enters the daily check.

### Failure discovery without selecting known gaps

The preselected observation ran from 13:00 to 13:02 UTC. Admit
notifications from 13:00:30 inclusive to 13:01:30 exclusive. Use the
intersection of the two programs' slot spans, bounded at each end
by the first observed slot at or after the corresponding time.
The four sockets stayed connected. All 280 slots produced a block.
Use later observed signatures as cursors and page backwards until
the histories cross the lower edge. Compare by slot, first signature
and outer error category.

The 29 mainnet history pages matched all 5,241 failures in the
PublicNode finalized blocks, with no extra failures. Each payer
debit equaled a positive fee. All 5,241 were instruction errors.
There were **zero account-loading failures of the type missed on
18 December**. Its discovery in a fresh interval remains untested.

The combined live view matched 5,232, missed nine and had 31 other
failed signatures absent from the corresponding finalized set.
There were three contradictory notifications for previously seen
slot and signature pairs. Preserve the first observation and mark
the live comparison **partial**. A clock cutoff can also exclude
notifications for an included block.

### First notification and final slot

A second observation ran from 13:30 to 13:34 UTC. Select every
signature seen in the inner three minutes. Use the first and last
30 seconds to check for repeats. The four sockets stayed connected.
There were 78,284 eligible signatures. Eight appeared in multiple
slots. Seven kept the same status and one switched between success
and failure. The latter also had a same-slot disagreement.

For each flag, try to select an unused stable signature with the same
first slot, program and initial success or failure. Compare direct
finalized mainnet receipts to PublicNode blocks. All seven stable-status
flags finalized successfully in another observed slot. All seven
comparisons finalized in their first slot. The status switch had no
eligible comparison, no available direct receipt and no signature in
its first finalized block. Its final status is unresolved.

These observations show why a replay should preserve local arrival
time and check the final position separately. The first receipt on
this observer can differ from the VM's. The observations cannot show
whether a particular trade could have been executed.
