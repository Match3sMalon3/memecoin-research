# Harness

`check.py` is the programme's supervisor: a program, not a model. See `docs/CRP-A1-proposed.md`.

```
python3 harness/check.py status     # start of every session
python3 harness/check.py check      # before every commit
python3 harness/tests.py            # 29 tests of the checker itself
```

One cycle, in order, each step its own commit:
1. `status` names the active queue item. If there is none, stop.
2. Copy `cycles/TEMPLATE/cycle.json` to `cycles/<ID>/cycle.json`, write the spec and the analysis script, put the script's sha256 in `analysis_code`, commit. No results yet. From then on the script cannot change: a change means a new cycle.
3. Run the work. Commit the results file named in the decision rule.
4. Write `cycles/<ID>/close.json` (`verdict`, `ledger_id`, and `reason` for a declared verdict), add the Ledger row, commit.
5. Run `status` again. It names the next item or says stop.

GitHub runs the same check on every push (`.github/workflows/harness.yml`).
