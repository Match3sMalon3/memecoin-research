#!/usr/bin/env python3
"""
q000_summary.py: turn the daily validation reports into the Q000 results file (computed, not written by hand).

Reads OUT/validation/YYYYMMDD.json (daily reports only; test windows are ignored) and writes the results file named
in the Q000 cycle's decision rule:
  consecutive_passing_days  passing days in a row ending at the latest validated day (gate: >= 7)
  fix_rounds                number of recorder versions used after the first (each change of version is a fix round)
  failed_after_max_fixes    1 if fix_rounds >= MAX_FIX_ROUNDS and the latest day failed, else 0
  days                      every day with passed/blocks/ci_low per kind, so the verdict can be audited
A day missing from the sequence (no report) breaks the run of passing days, like a failed day.

Usage: python3 q000_summary.py OUT RESULTS_JSON
"""
import calendar, glob, json, os, sys, time

MAX_FIX_ROUNDS = 3
KINDS = ("c", "a", "fail")


def summary(folder):
    reps = {}
    for f in glob.glob(os.path.join(folder, "validation", "*.json")):
        name = os.path.basename(f)[:-5]
        if len(name) == 8 and name.isdigit(): reps[name] = json.load(open(f))
    days = sorted(reps)
    vers = []
    for d in days:
        for v in reps[d].get("recorder_versions", []):
            if v not in vers: vers.append(v)
    run = 0
    if days:
        cur = calendar.timegm(time.strptime(days[-1], "%Y%m%d"))
        while True:
            d = time.strftime("%Y%m%d", time.gmtime(cur))
            if d in reps and reps[d]["passed"]: run += 1; cur -= 86400
            else: break
    fix_rounds = max(len(vers) - 1, 0)
    last_failed = bool(days) and not reps[days[-1]]["passed"]
    return dict(consecutive_passing_days=run, fix_rounds=fix_rounds, max_fix_rounds=MAX_FIX_ROUNDS,
                failed_after_max_fixes=int(fix_rounds >= MAX_FIX_ROUNDS and last_failed),
                recorder_versions=vers, latest_day=days[-1] if days else None,
                days=[dict(day=d, passed=reps[d]["passed"], blocks=reps[d]["random"]["blocks_ok"],
                           ci_low={k: reps[d]["random"][k]["ci_low"] for k in KINDS}) for d in days])


if __name__ == "__main__":
    out = summary(sys.argv[1])
    json.dump(out, open(sys.argv[2] + ".tmp", "w"), indent=1); os.replace(sys.argv[2] + ".tmp", sys.argv[2])
    print(json.dumps({k: out[k] for k in ("consecutive_passing_days", "fix_rounds", "failed_after_max_fixes", "latest_day")}))
