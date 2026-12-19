# Running the Q000 recorder

Q000 asks whether free infrastructure can capture the events needed for
a later study. A successful pilot or a running process does not establish
daily completeness, accurate wallet costs, or trading profitability.
See the [registration](Q000-C1-spec.md), [operational amendment](../cycles/Q000-C1/amendment-1.md)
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
and recovered files. They exclude most indexes, interrupted writes, logs
and future load. An outage or a recovery backlog can make the estimate
optimistic. Monitor actual free bytes too.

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
inclusive, disjoint pages of up to 5,000 slots. These endpoints have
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

`q000_results.json` is the original summary as of its latest report.
`q000_status.json` also records the latest audit date. A later day without
a report sets the current streak to zero. At least 300 random produced
blocks and a whole-block bootstrap lower 95% endpoint of at least 0.99
for **each** of curve trades, PumpSwap trades and failures are required
on seven consecutive UTC days. Reconnect blocks are diagnostic. The
unchanged cycle has a 21-day, three-fix budget. The log supplies recorder
versions. Keep evidence for every failure. Cycle close and subsequent work
still follow the queue and harness.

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
  inside the network fee. Unknowns stay unknown. There can be separate
  tips, other payers, token balance changes and non-trade transfers.
  Address history uses just one page of up to 1,000 entries before the
  latest sampled signature. Page exhaustion and a missing anchor are
  reported separately. The paired check matches the exact signature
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
