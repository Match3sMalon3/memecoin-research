# Q000-C1 operational amendment, 18 December 2026 UTC

Written before the first complete UTC day ended. The registered question,
cost and time budgets, six reference hashes, sampling, thresholds, version
count and decision rule are unchanged. This records how the deployment
differs from the pipeline description in the frozen spec.

* The 17 December startup is a partial day. The earlier tests have separate
  directories and window labels. Neither can supply a day or a fix round.
  The continuous recorder starts with version `pump_recorder v3.1 2026-12-17`.
  Changes to live collection must use a new version in the log. The summary
  still counts versions from the daily reports. Keep a separate release
  history for changes to recovery, transport and operations.
* The unit of durable storage is one UTC minute. The old hour-based
  recovery cannot distinguish a partial subscription from a complete slot.
  `recover_minutes.py` uses per-program continuity evidence, truncation and
  missing ranges to choose finalized blocks. It writes only the multiset
  difference. The validator's random choices are never an input to recovery.
* An observed slot range confined to a short part of a day can pass the
  reference test. Require collection to have started by midnight and check
  both boundary minutes for both venues and failures before sampling. A
  missing boundary is a gap. Internal gaps stay in the sampled range.
  Archive intake evidence separately from the score.
* At the daily run, snapshot sealed members and completed recovery work
  under the recovery lock. Run the registered programs on that fixed view.
  Check the score from its block evidence and corroborate the frame at a
  second endpoint. Keep incomplete checks pending and preserve the original
  report even when it fails. No selection of a better draw or repair of a
  scored day. Use only verified, dated reports in the summary. An absent day
  breaks the current streak even if the most recent report is older.
* Reports, operation logs, and recordings stay on the host. Uploads are
  disabled. Check space during collection and recovery. Stop before disk
  exhaustion and retain existing files. The measured pilot rate supersedes
  the spec's planning estimate for sizing, without changing the budget.
* The separate pool-identity and fee-access probes use development data.
  They inform feasibility and limitations. They do not produce new gate
  metrics, wallet returns, validation draws or an empirical decision.

This amendment cannot close the cycle. Report omissions, failed checks,
resource limits and protocol deviations alongside any eventual result.
See [operations](../../docs/Q000-operations.md) and the
[isolated deployment check](../../docs/Q000-live-check.md).
