# Q000-C1: recorder completeness gate (engineering)

Registered 4 Dec 2026, before any gate result exists. Queue item Q000 (approved by Don; D1: forward-only recording
on a free host). Frozen at registration with the cycle file; changes go in `cycles/Q000-C1/amendment-N.md`.

## Question
Can the free setup (Oracle Always Free VM, free public Solana RPC) record, every day for weeks, at least 99% of the
events Q001 needs?

## What is recorded (recorder v3, `recorder/pump_recorder.py`)
- pump.fun bonding-curve trades (full TradeEvent from pump.fun's official IDL, quote mint included);
- PumpSwap trades (BuyEvent/SellEvent), so positions held past graduation can be valued (in Aug–Sep 2026 most
  retail losses came from post-graduation PumpSwap positions, Gatto SSRN 7676458);
- failed transactions that touch either program (signature, slot, error, instruction names). On 4 Dec 46% of
  curve and 26% of PumpSwap transactions failed, so failures are a material cost;
- token creations, curve-to-pool migrations and pool creations (pool to mint map);
- transactions whose logs the node truncated (marked for backfill).
Only events emitted by the two programs themselves are decoded (log invoke stack), so look-alikes are ignored.
Per-transaction fees, priority fees and tips are not in logs. They are obtained when Q001 needs them, by wallet,
from `getSignaturesForAddress` and `getTransaction` (the wallet's lamport change per transaction covers all of
them). This is how Q000 point (1) is met for fees and tips; it is stated here so Q001's spec inherits it.

## Pipeline
Recorder (systemd, restarts on failure) → backfill every 15 min (`recorder/backfill_blocks.py`: every slot with
no live row, plus truncated-log slots, read from canonical blocks) → daily validation 02:30 UTC
(`validation/validate_blocks.py`) → gate summary (`validation/q000_summary.py`) → small reports uploaded to the
Hugging Face dataset `Subtl3/memecoin-research-data` under `q000/`. Installed by `deploy/install_vm.sh`.

## Gate (computed; Q000 numbers)
Per UTC day: at least 300 random produced blocks read; for each event kind (curve trades, PumpSwap trades,
failed transactions) the lower end of the 95% bootstrap interval of completeness, resampling whole blocks, is
at least 0.99, measured on recording plus backfill. Reconnect-window slots are reported, not gated.
- Supported: 7 consecutive passing days (`consecutive_passing_days >= 7`). A day with no report breaks the run.
- Disproved: after 3 fix rounds the latest day still fails (`failed_after_max_fixes >= 1`). A fix round is a new
  recorder version (VERSION string), counted from the recorder log, not declared.
The results file is written by `q000_summary.py` from the daily reports. The validator, the block reader,
the decoder and the summary script are hashed in `analysis_code`; changing any of them means a new cycle.

## Sandbox pre-check (not a gate result)
A 10-minute run on 4 Dec (12:08–12:18 UTC) with 60 random blocks gave 559/559 curve trades, 2,380/2,380
PumpSwap trades and 1,237/1,237 failed transactions; none of the 60 blocks had needed backfill. About 0.7% of
slots were whole blocks missed live and recovered by backfill. Ten minutes say nothing about reconnects,
daily load on a 1/8-OCPU VM, or multi-week stability, which is what the gate tests.

## Known risks
- The VM has 1/8 OCPU baseline; if the recorder falls behind, receive lag grows and the websocket may drop.
- Disk: about 3 GB per day. The 47 GB boot volume lasts about two weeks; resizing it to 200 GB (inside Always
  Free) gives about 60 days. The daily job logs disk use and warns at 85%.
- One effective websocket source (PublicNode has been silent); a single provider outage costs a day.
