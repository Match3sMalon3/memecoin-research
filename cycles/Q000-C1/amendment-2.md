# Q000-C1 storage amendment, 19 December 2026 UTC

Recorded while the first full-day audit was still pending, before any
transfer. The measured storage rate exceeds the planning estimate. The
owner authorized a bounded move of verified recordings to private local
storage if a zero-cost expansion cannot be confirmed. The budget, score,
sample, reference files, recovery policy and holdout are unchanged.

* Keep the 4 GiB stop threshold on the host. No automatic move, retention
  deletion, public dataset upload or paid service.
* Finish the original audit first. A day can be archived independently
  of whether it passed. Preserve failures, the exact member inventory, the
  original report, its supporting log and minute indexes. Preserve the
  slot list when the run used a saved frame.
* Verify the complete copy offline against the original receipt. Compare
  member digests at both ends before releasing any host copy. Keep a
  per-file receipt at both locations. A local archive can be the only
  surviving copy. A receipt by itself is insufficient for revalidation.
* Leave the active day, recovery batches, indexes, log, pending snapshots
  and minutes needed by the following day on the host. Preserve the
  overlapping inputs of every completed audit in its archive. If custody
  or free space is uncertain, keep the originals and stop at the reserve.
* A move must not improve apparent coverage or reduce the measured
  capture rate. Count the bytes of archived minutes in that rate and
  report unexplained missing members separately.

The scripts in the repository do not move or remove original recordings.
See [archive verification](../../docs/Q000-operations.md#verify-a-private-archive).
