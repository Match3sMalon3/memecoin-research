# Running the Q000 recorder

Q000 asks whether free infrastructure can capture the events needed for
a later study. A successful pilot or a running process does not establish
daily completeness, accurate wallet costs, or trading profitability.
See the [registration](Q000-C1-spec.md), [operational amendment](../cycles/Q000-C1/amendment-1.md),
[storage amendment](../cycles/Q000-C1/amendment-2.md)
and [deployment evidence](Q000-live-check.md).

## Review and install

Use a reviewed tree on Ubuntu 24.04 with Python 3.12, `python3-venv`,
systemd, `flock`, working TLS and passwordless sudo for the `ubuntu` user.
Confirm that the host and its storage are free for the intended duration.
Budget separately for capture, recovery, the OS, TLS traffic, and a 4 GiB
free-space reserve. A short pilot is a poor predictor of peak traffic.
There is no resizing, trading, upload, package upgrade or credential prompt
in the installer. It installs pinned Python wheels into an isolated release.

For local checks from the repository root on Linux or macOS with a supported
Python wheel set, run

```sh
python3 harness/check.py status
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r deploy/requirements.txt
.venv/bin/python recorder/tests_v3.py
.venv/bin/python -m unittest discover -s recorder -p 'test_*.py'
python3 harness/tests.py
python3 harness/check.py check
```

On the host, from the reviewed checkout or an archive of the reviewed commit,
run

```sh
bash deploy/install_vm.sh
cd /opt/pump/current
sha256sum --quiet -c FILES.sha256
systemctl is-enabled pump-recorder.service pump-backfill.timer pump-daily.timer
systemctl list-timers pump-backfill.timer pump-daily.timer --no-pager
```

The script validates the registration and units, switches `/opt/pump/current`
to a content-addressed release and retains older releases. Reinstalling an
identical build is safe. An audit-only update leaves the running capture
process in place. The active process can therefore have an older working
directory with identical capture files. For rollback, run the installer
from the earlier reviewed tree only after checking layout compatibility.
Never mix the old hour-based backfill with the indexed layout. Existing
legacy recordings require a separate directory or host. Preserve them.

## Inspect the running system

```sh
cd /opt/pump/current
data=/var/lib/pump/rec3
venv/bin/python validation/q000_health.py "$data"
systemctl show pump-recorder -p MainPID -p NRestarts -p MemoryCurrent
journalctl -u pump-recorder -u pump-backfill -u pump-daily -n 30 --no-pager
df -h "$data"
```

Health reads indexes and summaries. A nonzero exit flags an operational
problem. Check the most recent sealed minute, the age of both feeds, recovery
progress, unknown event counts, the last audited date, and **days of space
remaining**. Storage projections use elapsed wall time and compressed live
and recovered files, including the indexed sizes of moved minutes.
`live_bytes` counts local recording files. `moved_bytes` and
`moved_minutes` count absent files listed in a receipt tied to the
verified inventory. `missing_minutes` counts indexed files missing
without a valid receipt. This check cannot inspect storage off the host.
Projections exclude most indexes, interrupted writes, logs
and future load. An outage or a recovery backlog can make the estimate
optimistic. Monitor actual free bytes too.

Check `index_continuity` even when both feeds are current. It examines
the latest 1,440 full minutes since startup, with two minutes of grace
after each minute ends. It flags minutes with no index, including gaps
that ended before the latest heartbeat. This differs from a missing
file with a known index. Archived minutes retain their indexes. A live
gap may be recoverable. The health check neither reads nor changes the
registered sample, and an index alone cannot prove event completeness.

* **Live.** Two independent public endpoints each subscribe to both programs
  at confirmed commitment. These subscriptions can overlap. A connection drop
  on one socket does not imply a gap in all four. Deduplication is by
  transaction signature. Multiple events within a transaction stay distinct.
  `s` is the slot, `g` the signature, `n` the decoded event ordinal where
  present, and `r` receipt time in milliseconds. The collector does not
  establish canonical in-block order.
* **Files.** Closed `rec3_YYYYMMDD_HHMM.jsonl.gz` files have SHA-256, byte
  count, receipt limits, slot witnesses and row counts in `index/`. A
  graceful same-minute restart can append another gzip member. A crash
  leaves partial data in `interrupted/` on restart. Inspect that directory
  before diagnosing gaps. Never concatenate partial streams into a day.
* **Recovery.** Every 15 minutes, examine minutes settled for at least 20
  minutes. Retrieve a finalized block if either program lacks a continuous
  slot witness or a log was truncated. A jump marks both edges as suspect.
  This is a heuristic and can miss partial blocks. Store the candidate plan
  before querying blocks. Subtract live identities with multiplicity across
  neighboring minute files. Repaired events have `src=B`, `live=false`
  and a transaction position. They lack a live observation time and cannot
  be used as information available at a decision. A failed RPC leaves work
  pending. A lock collision defers the job to the next tick. A normal lag
  includes the settlement delay and timer interval. Check
  `backfill/progress.json`, `backfill/plans/` and `backfill/batches/`.
* **Limits.** A successful subscription, a closed minute and the presence
  of a row in a slot each give different evidence. A missed finalized
  event, an extra confirmed row and an erroneous fee can have different
  consequences. The registered gate measures the first of these. Investigate
  excess rows separately before using these records for economic work.

When remaining space drops below 4 GiB, capture exits with status 73
without a restart loop. Recovery also checks free space. The reserve is a
stop threshold checked periodically, not a filesystem quota. Other writers
can still consume space. There is no retention deletion. Stop cleanly
before maintenance, and restart only with adequate space and a healthy
volume. Reboot can reactivate enabled units. For a deliberate long pause
disable them as well.

```sh
sudo -n systemctl stop pump-daily.timer pump-backfill.timer
sudo -n systemctl stop pump-recorder.service pump-backfill.service pump-daily.service
# Once the maintenance is complete
sudo -n systemctl start pump-recorder.service pump-backfill.timer pump-daily.timer
```

## Read and verify the daily evidence

At 02:30 UTC the daily unit examines the preceding UTC day. A partial
startup, missing boundary minute or incomplete feed at an edge leaves a
dated reason in `audit/` and no qualifying report. Midday gaps remain in
the sampled range. The first and last finalized block times must also
cover the day to within one minute. The registered sample is defined by
receipt time, so some early slots can precede midnight on chain.

The validator uses the reference reader's existing `SOLANA_RPC_HTTP`
setting. The daily wrapper pins the public reader in `reader.json` before
starting and records its hostname in the final audit. PublicNode serves
the complete finalized range and full blocks. The Solana mainnet endpoint
corroborates the reported slot count, seeded draw and edge times with
inclusive, disjoint pages of up to 5,000 slots. If the peer becomes
unavailable late in this check, the wrapper retains the pages already
returned by that peer in memory for the bounded retries. A new process
reads every page again. A disagreement stops verification. These endpoints have
different operators. PublicNode also supplies recovery blocks, so the
second frame check alone cannot rule out a shared error in their contents.
Previously scored snapshots without a route retain the earlier mainnet
reader and PublicNode check. No issued score is replaced on a retry.

Daily validation uses a private view of sealed files under
`daily_inputs/YYYYMMDD/`. It uses hard links and a copy of the log. The
lock is released before the slow RPC stage. All recorded members are
retained. Failed validation scores are published as failures. The same
day cannot be rescored against later repairs. An unavailable peer can be
retried for corroboration using the original report. Check the journal
and retain any pending view on error. An incomplete audit cannot count.

After completion, `validation/YYYYMMDD.json` holds the original score.
`audit/YYYYMMDD.json` records the inventory and report digests, endpoint
cross-check and intake metadata. `audit/inputs/YYYYMMDD.json` lists the
member digests, including adjacent minutes and the then-available recovery
files. The log prefix remains verifiable after more lines are appended.
To recheck an already verified day without network access, use

```sh
cd /opt/pump/current
data=/var/lib/pump/rec3
day=YYYYMMDD  # replace with a verified UTC date
venv/bin/python validation/q000_daily.py "$data" --day "$day" --verify-only
```

To resume an interrupted check on its original file view, use the same
command without `--verify-only`. Never delete a report or snapshot to
change an outcome. If a timer was missed, record the gap. Do not
retroactively choose a better sample.

### Verify a private archive

For an owner-approved move, preserve a self-contained copy of every
member named in `audit/inputs/YYYYMMDD.json`, using its relative path.
Include adjacent-day minutes and the recovery files listed there.
Also copy the inventory itself, `audit/YYYYMMDD.json`, the original
validation report, the matching day's minute indexes, the recorded
prefix of `recorder_log.txt`, and any referenced `audit/frames/` file.
Retain the sorted prefix of
`backfill/batches/*.json` that hashes to `recovery_manifest_sha256`
in the original daily audit. Include receipts for empty batches.
The offline check requires the original receipts and verifies that
they reference exactly the recovery files in the inventory. On the
live host, it stops at the original digest so later receipts cannot
change an earlier check. Keep later batches outside a private copy.
Keep permissions private. Match the audit digest against the original
at the source. Run the verification command above with `data` set to
this archive's root. Check gzip integrity and the source and destination
hashes before releasing any source file. Keep the agreed free space at
both ends. The destination may become the only copy.

Keep at least the final two hours of the day on the host until the
next day's audit has finished and its overlapping inputs are secured.
Leave all recovery files in place. The daily reader inspects earlier
batches too. Never move pending inputs. The operator retains a receipt
under `audit/moves/YYYYMMDD-ID.json` at both ends. It contains
`version` (1), `day`, the original `inventory_sha256` and
`report_sha256`, and a `members` map of the moved minute basenames to
their exact inventory hashes. Each minute belongs to one receipt.
No raw data, paths to private storage or credentials belong in Git.

After a move, run `--verify-only` and any block-content checks against
the complete archive. They still require every original file and the
original index digest. A host-side receipt explains the location change
to health reporting only. It cannot satisfy a verification or a new
day's intake.

### When the block retention window is too short

The two local file scans can take hours. Check the oldest available
slot before resuming a delayed job. A provider can return a complete
`getBlocks` list and prune the oldest blocks before the reader needs
them. Preserve the full finalized list **before any draw** if that risk
is present. Use only the original frozen snapshot. Never interrupt a
sampled run to change providers or attach a frame to an issued score.

For a pending unscored day, while the public reader still has the range,
run this from the installed release with `day` and `data` set as above.
It reads index bounds and slot metadata only.

```sh
PYTHONPATH=recorder:validation venv/bin/python - "$data" "$day" <<'PY'
import sys, time
from pathlib import Path
from public_rpc import Client, DEFAULT
from q000_store import atomic, read, sha
from q000_transport import check_frame
root, day = Path(sys.argv[1]), sys.argv[2]
snap = root / "daily_inputs" / day
info = read(snap / "intake.json")
target = root / ("frame-" + day + ".json")
if target.exists() or any((p / "validation" / (day + ".json")).exists() for p in (root, snap)):
    raise SystemExit("existing frame or report")
if sha(snap / "members.json") != info["inventory_sha256"]:
    raise SystemExit("changed inventory")
indexes = [read(root / "index" / (p.name[5:18] + ".json"))
           for p in snap.glob("rec3_" + day + "_????.jsonl.gz")]
lo, hi = min(d["lo"] for d in indexes), max(d["hi"] for d in indexes)
client = Client(DEFAULT, interval=2.5)
now = int(time.time())
slots = client.produced(lo, hi)
times = [client.call("getBlockTime", [s]) for s in (slots[0], slots[-1])]
frame = dict(peer=client.peer, start=lo, end=hi, observed_utc=now, day=day,
             inventory=info["inventory_sha256"], times=times, slots=slots)
check_frame(frame, info)
atomic(target, frame)
print(sha(target), len(slots), times)
PY
venv/bin/python validation/q000_daily.py "$data" --day "$day" \
  --saved-frame "$data/frame-$day.json"
```

The wrapper binds the list to the day's inventory, keeps a copy under
`audit/frames/` and records its digest before launching the original
validator. A temporary loopback service answers just two requests from
the reference reader. It returns the preserved slots for the requested
inclusive range and forwards full finalized block requests to Solana
mainnet. No transaction or RPC error is synthesized or edited. The
service ends with the reader. The original retry policy, sample seeds
and block counts still apply. On interruption, resume on the same
snapshot. Its saved route is retained.

Each slot of a preserved range used for scoring must agree with the
other provider's paged response before publication. Check `reader`
for the slot list provider and `block_reader` for any separate provider
of full blocks. Archive verification also replays the draw from that
list. On a delayed run the second content check below may report blocks
already pruned from the shorter history. Keep those omissions visible.

`q000_results.json` is the original summary as of its latest report.
`q000_status.json` also records the latest audit date. A later day without
a report sets the current streak to zero. At least 300 random produced
blocks and a whole-block bootstrap lower 95% endpoint of at least 0.99
for **each** of curve trades, PumpSwap trades and failures are required
on seven consecutive UTC days. Reconnect blocks are diagnostic. The
unchanged cycle has a 21-day, three-fix budget. The log supplies recorder
versions. Keep evidence for every failure. Cycle close and subsequent work
still follow the queue and harness.

## Check finalized block contents after the score

For a verified day, an optional read-only audit reuses its exact 300
random slots, intake inventory and log prefix. Run it separately from
the scheduled jobs. A window report cannot substitute for a verified day.

```sh
cd /opt/pump/current
data=/var/lib/pump/rec3
day=YYYYMMDD  # replace with a verified UTC date
nice -n 15 venv/bin/python validation/q000_window_audit.py \
  --verified-day "$data/validation/$day.json"
```

The command verifies the archived files and indexes locally before
reading blocks from the other full-block provider. It
ignores subsequent recovery files. It matches within each slot, checks
normalized payloads and reports excess events by source when the
signature is absent from the finalized slot. Other extra rows can be
duplicate copies or different events under a known signature. Counts
refer to **rows**, which may share a signature. The diagnostic never
writes the recording, a new draw or a replacement score.

Read `blocks.checked`, unavailable counts and `reference_disagreement`
before interpreting the totals. An incomplete or disagreeing comparison
exits nonzero. Even when the two sources agree, the count of extra rows
can be positive. An absent signature in a block does not establish that
it never finalized elsewhere. Fee and outcome attribution need separate
transaction evidence. The check shares the registered event schemas
and cannot detect every decoder error.

One reason to check within each slot is that the frozen
[reader](../validation/validate_blocks.py) pools identities from the
random and reconnect slots before matching each block. Those
[identities](../recorder/blocks.py) omit the slot. If a notification
was seen only in a selected reconnect slot but the transaction finalized
in a different selected random slot, the registered reader can still
credit the transaction. A synthetic regression test reproduces this
case. The independent diagnostic requires agreement within the same
slot. Neither check changes the original report.

In `differences`, inspect `changed_total_blocks` first. It counts
blocks where the reference event total for that kind changed. When
the totals agree, `fewer_same_slot_matches` and
`more_same_slot_matches` count **events** by the direction of the
difference from registered matches. A discrepancy can also come from
different block data or decoding. Never attribute one to a slot change
without checking the original signatures and positions. A block with
several discrepancies contributes once to `blocks.reference_disagreement`.

The `availability` counts partition the checked reference rows of each
gated kind. Compare the local receipt in milliseconds with the
[estimated block time](https://solana.com/developers/docs/rpc/http/getblocktime)
in whole seconds. Keep negative differences separate. The other ranges
end at 5, 15 and 60 seconds inclusive, with a final group above 60.
For repeated identities in a slot, use the earliest valid receipts up
to the number of reference occurrences. Untimed live matches have a
separate count. Extra copies do not earn credit. Omitted buckets have
zero observations. `recovery_only` and `missing` carry no live timestamp.
These counts exclude unreadable blocks. They measure what was logged,
with uncertainty from both clocks and the observer's own processing.
They cannot establish network latency, display time or an executable price.

`visibility` checks what a replay would show for one market in one slot.
Compare the successful trade identities, with multiplicity, for a single
curve mint or PumpSwap pool. Never count a later repair as a live event.
At 5, 15 and 60 seconds after estimated block time, the `receipt` view
can show each trade immediately on receipt. The `minute` view waits for
the next UTC minute boundary. Both assume zero additional work or delay.
Actual file publication and user display times are unknown.

Start with `summary.reference_groups` less `excluded_reference_groups`.
One missing block clock, invalid receipt or receipt before the block
clock excludes that entire group from the timing comparison. A group
with no live copy still counts as missing. For each view the groups
with finalized trades split into `exact`, `missing_only`, `extra_only`
and `both`. Within `both`, `equal_count_different_events` flags cases
where the right number of rows hides the wrong events. A late extra
can make a previously exact view incorrect. `exact_multiple_groups`
uses only `timed_multiple_groups` with two or more reference trades,
including repeated trades in a single transaction.

Use `visible_live_only_groups` for additional markets with no reference
trade in that slot. Their observations count toward `extra_trades`.
For either view, `matched_trades` plus `missing_trades` must account for
all reference trades except those in excluded groups. With no exclusions,
the receipt matches must reproduce the cumulative `availability` bins
for both trade kinds together. The same market can occur in several
slots. These figures cannot establish completeness over an entire
decision window.

Read `receipt_order` to check ordering within a block. Group transactions
by curve mint or PumpSwap pool within each slot. Count each distinct
transaction position once per group and compare all pairs. For a
transaction with several matching events, take the earliest valid live
receipt in that group. `ordered` and `inverted` are strict comparisons
with the finalized transaction positions. `tied` means the millisecond
timestamps agree. `untimed` means at least one side has no live clock.
These four counts sum to `pairs`. Only groups with two or more positions
contribute. A busy market in one block can contribute many pairs. Pairs
are dependent and should not be treated as independent observations.

The `failed` section describes **reference transactions** irrespective
of whether they arrived live. The registered filter includes failures
that list a program address. Use the following mutually exclusive groups.

* `invocation_evidence` means an inner instruction targeted a venue or
  the runtime logged a venue invocation. This can include non-trade calls.
* `indeterminate` means positive evidence was absent and the logs or
  instructions were unavailable, truncated or malformed.
* `planned_only` means a direct venue instruction was in the message
  without a recorded invocation.
* `account_reference_only` means the address was present with none of
  the above evidence. A router could have failed before calling a venue.

For a fee comparison, inspect `fee_known`, `payer_checked` and
`payer_debit_equals_network_fee` separately. A missing balance is unknown.
None of these counts can identify a particular trade or customer. Keep
the network cost and the attribution decision separate.

`failure_delivery` splits those same reference failures by first
available evidence in the finalized slot. The groups are `live`,
`recovery_only` and `missing`. `logs_null` requires an explicit null,
while `logs_unspecified` counts missing fields. `account_data_limit`
counts `MaxLoadedAccountsDataSizeExceeded` errors. Within that subset,
`limit_no_execution_details` requires zero compute units and explicit
nulls for both the logs and inner instructions. Of those transactions,
`limit_no_execution_debit_verified` counts a strictly positive fee and
an equal payer debit. Solana can [charge a fee during account loading](https://solana.com/developers/docs/core/transactions/transaction-pipeline)
before any instruction executes. A continuous log subscription alone
cannot establish that such charges were absent. This diagnostic never
adds rows or changes a score.

### Check discovery of missed fees

Use a verified date and its complete archive. This optional command
reads only the existing random blocks with a failure deficit. It needs
no network requests when there are no such blocks.

```sh
venv/bin/python validation/q000_failure_history.py "$data/validation/$day.json"
```

For each program, use the earliest later **live** trade within 16 slots
as the cursor, sorting by signature for ties. Search up to three pages
of 1,000 [program history entries](https://solana.com/developers/docs/rpc/http/getsignaturesforaddress).
The last page must cross below the slot in question. Check the order
and uniqueness of the entries before counting any entry from that page.
Compare failures by slot, signature and outer error variant against the
finalized block, including addresses from lookup tables. Check each
program separately and count a shared signature once in the union.
The original match and reference counts must agree for that block.

For up to 60 originally absent failures found by this method, in slot
and signature order, check a [direct receipt](https://solana.com/developers/docs/rpc/http/gettransaction)
for the same slot, signature, error variant, payer, fee and balance
change. Require the payer's debit to equal a positive fee. The summary
contains counts only. An incomplete search, changed reference, missing
or extra failure, receipt limit or disagreement produces a nonzero exit.
Check `blocks`, `history`, `all_failures`, `discovery` and `confirmed`
for the actual scope. `complete` refers only to these checks on those
blocks. Even an empty set of checks can finish successfully.

All three requests use the same mainnet endpoint. The selected blocks
already have known misses, so this check cannot measure a general miss
rate. Never run it as recovery or use it to change an existing score.

## Separate development checks

Use a development directory. These commands are optional, read public
chain data, and must never write a gate report or modify recorded events.
Do not run multiple bulk checks against the same endpoint concurrently.
Keep raw records, identifiers, evidence and logs out of Git.

```sh
dev=/path/to/development-recording
venv/bin/python validation/q000_pools.py "$dev"/rec3_*.jsonl.gz \
  --evidence "$dev"/pairs.q000-pairs.jsonl
venv/bin/python validation/q000_cost_probe.py --per-kind 60 --history "$dev"/rec3_*.jsonl.gz
venv/bin/python validation/q000_cost_probe.py --per-kind 60 --history-pages 5 "$dev"/rec3_*.jsonl.gz
venv/bin/python validation/q000_cost_probe.py --per-kind 60 --compare-blocks "$dev"/rec3_*.jsonl.gz
# Only for a completed indexed 300-block window, using its existing random draw
venv/bin/python validation/q000_window_audit.py "$dev"/validation/window_START_END.json
```

* The pool probe queries a finalized 107-byte prefix per traded pool in
  batches of at most 100. It checks the owning program, discriminator,
  address seeds, and agreement with available creation events. Unresolved
  accounts are explicit. A later lookup establishes asset identity, never
  historical prices, reserve state or contemporaneous knowledge. Input
  counts are scoped to the named files. Include relevant recovered files
  when auditing a combined record.
* The cost probe draws deterministic distinct signatures per kind. Routed
  transactions can appear in two kinds. It checks fee payer, balances,
  observed in-transaction transfers to a dated list of Jito tip accounts,
  and conditional priority-fee arithmetic. The priority fee is already
  inside the network fee. Legacy and v0 use compute-budget instructions.
  For v1 the total lamports come directly from
  [`transactionConfig.priorityFee`](https://solana.com/developers/docs/rpc/json-structures).
  An explicit null denotes an unset field and therefore a zero priority
  fee under [SIMD-0385](https://github.com/solana-foundation/solana-improvement-documents/blob/main/proposals/0385-transaction-v1.md).
  Missing fields and malformed amounts stay unknown. The separate
  cross-check subtracts an assumed per-signature base fee only when
  the signatures and header agree and no known signature precompile
  is present. There can be separate
  tips, other payers, token balance changes and non-trade transfers.
  The `--history` check reads one page of up to 1,000 entries before the
  latest sampled signature. For a bounded follow-up use `--history-pages`
  with a cap of 1–10 pages per address. The next cursor is the last
  signature on a full page, even if it shares a slot with the target.
  A repeated signature or a jump forward in slot order invalidates
  that page. Previously verified pages retain their matches.
  Payers and named event users share requests for the same address and
  keep separate counts. A later page can rediscover a known transaction
  without proving that the entire wallet history is available.
  `found_on_page_N` is part of `found`. Page exhaustion, RPC errors and
  the absence of a later anchor are separate from a missing match.
  Only direct receipts that passed the structural checks enter the
  history check. The paired check matches the exact signature
  in a finalized block at another endpoint and compares receipt fields.
  Neither method proves complete wallet history or economic attribution.
* The window diagnostic compares the original random stratum with
  another endpoint, including slot, event multiplicity, and extra rows.
  It checks normalized event fields apart from transport and instruction
  annotations. Both decoders rely on the same registered IDLs. Agreement
  cannot detect every shared decoding mistake or prove future coverage.

Reference material includes the [PumpSwap account schema](https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_SWAP_README.md),
[Solana account lookup](https://solana.com/docs/rpc/http/getmultipleaccounts),
[transaction lookup](https://solana.com/docs/rpc/http/gettransaction),
[address history](https://solana.com/docs/rpc/http/getsignaturesforaddress),
[fee structure](https://solana.com/docs/core/fees/fee-structure) and
[Jito tip accounts](https://docs.jito.wtf/lowlatencytxnsend/#gettipaccounts).
