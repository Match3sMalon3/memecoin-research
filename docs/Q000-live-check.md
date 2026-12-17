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
