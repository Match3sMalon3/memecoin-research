# Research state inventory (29 Nov 2026, 05:30 Zurich)

Where everything lives, what version it is, and what is still wrong. Hashes for every data file are in `data_manifest/MANIFEST.json`.

## 1. Locations
| Location | Holds | Reachable by |
|---|---|---|
| claude.ai project "Something has to change" | `claude/memecoin-BRIEF.md`, `claude/memecoin-LEDGER.md`, `claude/memecoin-RC01-frozen-spec.md`, two historical write-ups | Don, Claude |
| Claude's cloud workspace (temporary, `/home/claude`) | All analysis code, 15 Oct and Jun–Jul data, RC01, validation runs | Claude only; lost when the session ends |
| Don's Mac `~/pump` | Running recorder, its output `pump_data/`, `check_coverage.py` | Don only (Claude has no access) |
| This repository (prepared, not yet pushed) | Code, protocols, results, manifest | Everyone once pushed to a private GitHub repo |
| HF dataset `Subtl3/memecoin-research-data` (private) | Data, once uploaded; currently only `.gitattributes` | Don, ChatGPT, Claude (read) |

## 2. Documents
| File | Version | Note |
|---|---|---|
| `docs/BRIEF.md` | v1.1 (28 Nov) | Unchanged. Proposed change pending Don: completeness gate for recorder days (RC01 spec). |
| `docs/LEDGER.md` | 29 Nov | Adds L10, L11, RC01-dev, D05–D08, P01–P02, Mayhem findings, assumptions, open questions |
| `docs/RC01-frozen-spec.md` | 29 Nov | Frozen before any recorder data was opened |
| `docs/historical/*.md` | 17 Nov | Verbatim copies |

## 3. Code
| File | Version / sha256 (first 12) | Status |
|---|---|---|
| `recorder/pump_recorder.py` | ae2e012631ea | Running on Don's Mac. Single effective connection (PublicNode silent). Known gaps: L10, D07, D08. |
| `recorder/check_coverage.py` | v2, 30466c8aae8b | Continuity monitor only (D06) |
| `recorder/repair_gaps.py` | 9746213ca1cc | Not re-validated after token-side switch; never delivered to Don |
| `validation/validate_blocks.py` | a48ff28f51a2 | Tested on two Claude recordings (L10, L11) |
| `data_build/rebuild_paths.sql` | 29 Nov | Reproduces `paths.parquet` exactly (P02 resolved) |
| `rc01/*.py` | 29 Nov | Barriers pass (B5 v2), frozen spec written, dev results in `rc01/results/` |
| `analysis/legacy/*` | 17 Nov | As run; hard-coded workspace paths; `w.db` not preserved (5.7 GB cache, rebuildable from `build.sql`/`wallets.sql` + Slinky21 subset) |

## 4. Data (staged for the HF dataset; 2.6 GB, 47 files)
| HF path | Files | Size | Rows | Provenance |
|---|---|---|---|---|
| `raw/pumpdatafun_2026-10-15/` | 6 | 1,173 MB | 21.9M | Upstream CC-BY-4.0; `d0`–`d3` = all 21,801,882 landed trades (failed rows not downloaded), plus launches and events |
| `raw/slinky21_2026-06-05_07-14_subset/` | 19 | 1,270 MB | 27.7M | Upstream MIT; 10-column subset, agent rows removed at download (`ingest.py`) |
| `derived/oct15/paths.parquet` | 1 | 99 MB | 3,084,591 | `rebuild_paths.sql` |
| `results/legacy/` | 5 | 17 MB | | grids (L05–L07), wallet clusters (L03), sample logs |
| `results/rc01/` | 7 | <1 MB | | frozen params, search record, dev results, null, barrier log |
| `prospective/claude_workspace/2026-11-29/` | 9 | 72 MB | | single- and two-connection test recordings and validation reports |
| `prospective/don_mac/` | – | ~ | ~1.36M trades (13 h+) | **On Don's Mac only. Not yet uploaded.** |

Not uploaded (rebuildable caches): `toks.pkl`, `toks_rc01.pkl` (pickles), `w.db`, `ev_examples.pkl`.

## 5. Outstanding defects and open items
- D05: L04–L08 need re-running without Mayhem-agent trades in demand features.
- D06/L10: event completeness of Don's recording unknown; expected below 100% (single connection lost ~11% of events here).
- D07/D08: recorder schema lacks quote mint, Mayhem flag, transaction index.
- `repair_gaps.py` unvalidated.
- Upstream dataset revisions at download not recorded.
- Q1–Q4 in the LEDGER.
