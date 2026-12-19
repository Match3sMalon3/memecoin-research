# memecoin-research

Research programme testing whether a repeatable, observable decision advantage exists in pump.fun's bonding-curve phase after fees, price impact, failed transactions and achievable delay. Governed by `docs/BRIEF.md` (v1.1); every result and defect is in `docs/LEDGER.md`.

This repository holds code, protocols and small results. Historical data lives in the private Hugging Face dataset `Subtl3/memecoin-research-data`, pinned by `data_manifest/MANIFEST.json` (sha256 per file). Q000 keeps recordings on the host or in an owner-approved private archive after verification. See [Q000 operations](docs/Q000-operations.md) for installation, health checks and recovery.

## Layout
| Path | What |
|---|---|
| `docs/BRIEF.md` | Research protocol (v1.1). Changes only by Don's decision. |
| `docs/LEDGER.md` | Hypotheses, verdicts, defects, data findings, assumptions, open questions |
| `docs/RC01-frozen-spec.md` | RC01 frozen parameters and prospective-test plan |
| `docs/historical/` | Earlier study write-ups, verbatim |
| `recorder/pump_recorder.py`, `recorder/recover_minutes.py` | Q000 live receipt and finalized-block recovery |
| `validation/q000_daily.py` | Check UTC eligibility and run the registered validator and summary |
| `recorder/check_coverage.py` | v2 token-side reserve-chain monitor (continuity only, see D06) |
| `recorder/repair_gaps.py` | Gap backfill via getSignaturesForAddress. **Not re-validated since the token-side switch; do not use for research data yet.** |
| `validation/validate_blocks.py` | Event completeness vs canonical blocks (the data gate) |
| `validation/rec_instr.py`, `fulldec.py`, `rpc.py` | Instrumented recorder, full IDL TradeEvent decoder, RPC helper |
| `data_build/rebuild_paths.sql` | Reproduces the 15 Oct dev table `paths.parquet` exactly |
| `rc01/` | RC01 code (`build.py` → `barriers.py` → `main.py` → `null.py`) and `results/` |
| `analysis/legacy/` | Jun–Jul and 15 Oct studies (L01–L09), as run. Paths are workspace-specific. |
| `data_manifest/` | Manifest, hashing script, upstream dataset cards |

## Reproduce RC01 development results
```
pip install numpy pandas pyarrow duckdb
# fetch data/derived/oct15/paths.parquet from the HF dataset (or rebuild it with data_build/rebuild_paths.sql)
cd rc01 && python3 build.py && python3 barriers.py && python3 main.py && python3 null.py 100
```
`main.py` writes `frozen_lat*.json` before computing holdout statistics. Compare outputs with `rc01/results/`.

## Independent verification
A referee (ChatGPT or a fresh Claude session) should receive `docs/BRIEF.md`, `docs/RC01-frozen-spec.md`, the code and the results, and be told to break them (BRIEF rule 5). Log the review in the LEDGER.

## Rules that bind everyone working here
No paid data or compute, no live trades, no real money without Don's explicit decision. No credentials in this repository or the dataset.
