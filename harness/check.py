#!/usr/bin/env python3
"""Deterministic gate for the research programme (proposed CRP amendment A1).

Standard library only. No model is involved in any decision made here.

    python3 harness/check.py status            what is active, what is missing, what is next
    python3 harness/check.py check [--strict] [--base REV]

Exit codes: 0 pass, 2 rule violation, 3 could not verify (only with --strict).

Scope: cycles registered under cycles/<ID>/cycle.json. Cycles that predate the
harness (RC01-RC06, SG, LT, IAD, MIE, GT-01..12, CE-01/02) are not checked.
"""
import argparse, hashlib, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = "docs/QUEUE.md"
OWNER_FILE = "harness/OWNER.json"
# Only commits by the owner (harness/OWNER.json) may change these, once they exist on the base branch.
OWNER_PATHS = [QUEUE, "harness", ".github/workflows"]
# These need a sign-off line in every commit that changes them.
PROTECTED = ["docs/BRIEF.md", "docs/CRP-v1.0.md", "docs/ECP-v1.0.md"]
TRAILER = "Don-approved:"
Q_STATUS = {"approved", "proposed", "parked"}
EVIDENCE = {"empirical", "engineering", "source", "mathematical"}
COMPUTED = ["supported within scope", "disproved within scope", "inconclusive"]
DECLARED = ["implementation defective", "data unavailable", "not accessible to us"]
REQUIRED = ["id", "queue_item", "registered", "brief_dependency", "evidence_class",
            "decision_at_stake", "if_supported", "if_disproved",
            "competing_explanations", "data", "variants", "budget", "spec"]
MAX_VARIANTS = 3
MAX_THEORY_RUN = 2
CONTROL_ROLES = ("positive", "negative", "cross_check")
OPS = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
       "<": lambda a, b: a < b, "<=": lambda a, b: a <= b}


def git(*args, root=None):
    r = subprocess.run(["git", *args], cwd=root or ROOT, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def parse_queue(text):
    """Rows look like: | Q001 | approved | empirical | D/RD05 | no | item | decision |"""
    rows, errs = [], []
    for line in text.splitlines():
        if not re.match(r"^\|\s*Q\d+", line):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 7:
            errs.append(f"QUEUE: row {c[0]} has {len(c)} columns, 7 needed")
            continue
        row = dict(id=c[0], status=c[1].lower(), evidence=c[2].lower(), dep=c[3],
                   holdout=c[4].lower(), item=c[5], decision=c[6], raw=line.strip())
        if row["status"] not in Q_STATUS:
            errs.append(f"QUEUE: {row['id']} status '{c[1]}' not in {sorted(Q_STATUS)}")
        if row["evidence"] not in EVIDENCE:
            errs.append(f"QUEUE: {row['id']} evidence '{c[2]}' not in {sorted(EVIDENCE)}")
        if not row["dep"] or not row["decision"]:
            errs.append(f"QUEUE: {row['id']} needs a BRIEF dependency and a decision it informs")
        rows.append(row)
    ids = [r["id"] for r in rows]
    for i in sorted(set(ids)):
        if ids.count(i) > 1:
            errs.append(f"QUEUE: duplicate id {i}")
    return rows, errs


def load_cycles(root):
    out, errs = [], []
    base = root / "cycles"
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        f = d / "cycle.json"
        if not d.is_dir() or d.name == "TEMPLATE" or not f.exists():
            continue
        try:
            c = json.loads(f.read_text())
        except json.JSONDecodeError as e:
            errs.append(f"{d.name}: cycle.json is not valid JSON ({e})")
            continue
        c["_dir"], c["_close"] = d, None
        if (d / "close.json").exists():
            try:
                c["_close"] = json.loads((d / "close.json").read_text())
            except json.JSONDecodeError as e:
                errs.append(f"{d.name}: close.json is not valid JSON ({e})")
        out.append(c)
    return out, errs


def lookup(obj, dotted):
    for k in dotted.split("."):
        obj = obj[k]
    return obj


def computed_verdict(cycle, root):
    """Verdict from the pre-registered rule and the results file. None if no rule."""
    rule = cycle.get("decision_rule")
    if not rule:
        return None, None
    res = json.loads((root / rule["results_file"]).read_text())
    def holds(cond):
        v = lookup(res, cond["key"])
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"{cond['key']} is not a number")
        return OPS[cond["op"]](v, cond["value"])
    failed = [c.get("role", c["key"]) for c in rule.get("controls") or [] if not holds(c)]
    if failed:          # a failed control means the pipeline cannot be trusted, whatever the primary says
        return DECLARED[0], None
    s, d = holds(rule["supported_if"]), holds(rule["disproved_if"])
    if s and d:
        return None, "decision rule is contradictory: both conditions hold"
    return (COMPUTED[0] if s else COMPUTED[1] if d else COMPUTED[2]), None


def completes(c):
    return bool(c["_close"]) and c["_close"].get("verdict") != "implementation defective"


def active_item(rows, cycles):
    done = {c.get("queue_item") for c in cycles if completes(c)}
    for r in rows:
        if r["status"] == "approved" and r["id"] not in done:
            return r
    return None


def check_cycle(c, rows, manifest, root):
    e, cid = [], c["_dir"].name
    for k in REQUIRED:
        if k not in c or c[k] in ("", None):
            e.append(f"{cid}: missing field '{k}'")
    if e:
        return e
    if c["id"] != cid:
        e.append(f"{cid}: id '{c['id']}' does not match the folder name")
    row = next((r for r in rows if r["id"] == c["queue_item"]), None)
    if row is None:
        return e + [f"{cid}: queue item {c['queue_item']} is not in {QUEUE} (off-queue work)"]
    if row["status"] != "approved":
        e.append(f"{cid}: queue item {row['id']} is '{row['status']}', not approved by Don")
    if c["evidence_class"] != row["evidence"]:
        e.append(f"{cid}: evidence class '{c['evidence_class']}' differs from the queue ({row['evidence']})")
    if c["if_supported"].strip().lower() == c["if_disproved"].strip().lower():
        e.append(f"{cid}: both outcomes lead to the same action, so the cycle decides nothing")
    if not isinstance(c["competing_explanations"], list) or not c["competing_explanations"]:
        e.append(f"{cid}: at least one competing explanation is required")
    if not isinstance(c["variants"], list) or not 1 <= len(c["variants"]) <= MAX_VARIANTS:
        e.append(f"{cid}: 1 to {MAX_VARIANTS} variants allowed (BRIEF rule 1)")
    if c["evidence_class"] == "mathematical" and not c.get("evidence_bridge"):
        e.append(f"{cid}: a mathematical cycle must name the observable evidence it leads to (evidence_bridge)")
    if c["evidence_class"] in ("empirical", "engineering") and not c.get("decision_rule"):
        e.append(f"{cid}: an {c['evidence_class']} cycle needs a decision_rule so the verdict is computed, not written")
    if not (root / c["spec"]).exists():
        e.append(f"{cid}: spec {c['spec']} does not exist")
    for p in c["data"]:
        if c["evidence_class"] != "engineering" and p not in manifest:
            e.append(f"{cid}: data '{p}' is not in data_manifest/MANIFEST.json")
    if c.get("uses_holdout"):
        if row["holdout"] != "yes":
            e.append(f"{cid}: uses the holdout but the queue row does not authorise it")
        frozen = c.get("frozen_code") or {}
        if not frozen:
            e.append(f"{cid}: holdout use requires frozen_code (path -> sha256)")
        for p, h in frozen.items():
            f = root / p
            if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != h:
                e.append(f"{cid}: frozen code {p} is missing or changed since it was frozen")
    if c["evidence_class"] in ("empirical", "engineering"):
        code = c.get("analysis_code") or {}
        if not isinstance(code, dict) or not code:
            e.append(f"{cid}: an {c['evidence_class']} cycle must hash the code that writes its results "
                     "(analysis_code: path -> sha256) at registration")
        else:
            for p, h in code.items():
                f = root / p
                if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != h:
                    e.append(f"{cid}: analysis code {p} is missing or changed since registration")
    rule = c.get("decision_rule")
    if rule and c["evidence_class"] == "empirical":
        ctl = rule.get("controls") or []
        roles = {x.get("role") for x in ctl if isinstance(x, dict)}
        if not set(CONTROL_ROLES) <= roles:
            e.append(f"{cid}: an empirical cycle needs decision_rule.controls with roles {', '.join(CONTROL_ROLES)}: "
                     "positive (a planted effect is recovered), negative (shuffled data shows nothing beyond chance), "
                     "cross_check (two independent computation routes agree)")
        for x in ctl:
            if not isinstance(x, dict) or x.get("op") not in OPS or "key" not in x \
                    or not isinstance(x.get("value"), (int, float)):
                e.append(f"{cid}: each control needs role, key, op in {sorted(OPS)} and a numeric value")
    if rule:
        for k in ("supported_if", "disproved_if"):
            cond = rule.get(k) or {}
            if cond.get("op") not in OPS or "key" not in cond or not isinstance(cond.get("value"), (int, float)):
                e.append(f"{cid}: decision_rule.{k} needs key, op in {sorted(OPS)} and a numeric value")
        if not rule.get("results_file"):
            e.append(f"{cid}: decision_rule.results_file is required")
    return e


def check_close(c, root):
    e, cid, cl = [], c["_dir"].name, c["_close"]
    v = cl.get("verdict")
    if v not in COMPUTED + DECLARED:
        return [f"{cid}: verdict '{v}' is not one of the six BRIEF verdicts"]
    if v in DECLARED and not cl.get("reason"):
        e.append(f"{cid}: verdict '{v}' needs a written reason")
    if v in COMPUTED and c.get("decision_rule") and not e:
        try:
            cv, err = computed_verdict(c, root)
        except (OSError, KeyError, TypeError, ValueError) as x:
            return e + [f"{cid}: results cannot be evaluated against the decision rule ({x!r})"]
        if err:
            e.append(f"{cid}: {err}")
        elif cv == DECLARED[0]:
            e.append(f"{cid}: a registered control failed (planted effect not recovered, null not clean, or the two "
                     f"computation routes disagree), so the result cannot be read: the verdict is '{DECLARED[0]}'")
        elif cv != v:
            e.append(f"{cid}: recorded verdict '{v}' but the registered rule gives '{cv}'")
    lid = cl.get("ledger_id", "")
    ledger = (root / "docs/LEDGER.md").read_text() if (root / "docs/LEDGER.md").exists() else ""
    if not lid or not re.search(rf"^\|\s*{re.escape(lid)}\s*\|", ledger, re.M):
        e.append(f"{cid}: no Ledger row '{lid}'")
    return e


def first_commit(path, root):
    rc, out = git("log", "--diff-filter=A", "--format=%H", "--", path, root=root)
    return out.splitlines()[-1] if rc == 0 and out else None


def check_order(c, root):
    """Registration must be committed before results exist, and stay frozen afterwards."""
    cid, e = c["_dir"].name, []
    rel = lambda p: str(Path(p).relative_to(root)) if Path(p).is_absolute() else p
    reg = rel(str(c["_dir"] / "cycle.json"))
    inputs = set((c.get("analysis_code") or {}) if isinstance(c.get("analysis_code"), dict) else {})
    outputs = [rel(str(p)) for p in c["_dir"].iterdir() if p.name not in ("cycle.json",)
               and not p.name.startswith("amendment") and rel(str(p)) not in inputs]
    rf = (c.get("decision_rule") or {}).get("results_file")
    if rf and rf not in outputs and (root / rf).exists():
        outputs.append(rf)
    if not outputs:
        return e, True
    if git("rev-parse", "--is-shallow-repository", root=root)[1] != "false":
        return e, False
    a = first_commit(reg, root)
    if a is None:
        return e, True  # registration not committed yet; nothing to compare
    for out in outputs:
        b = first_commit(out, root)
        if b is None:
            continue  # not committed yet; checked once it is
        if a == b or git("merge-base", "--is-ancestor", a, b, root=root)[0] != 0:
            e.append(f"{cid}: {out} was not committed after the registration (pre-registration broken)")
            continue
        for frozen in (reg, c.get("spec", "")):
            if not frozen:
                continue
            rc, later = git("log", "--format=%H", f"{b}~1..HEAD", "--", frozen, root=root)
            if later:
                e.append(f"{cid}: {frozen} changed at or after results appeared; use cycles/{cid}/amendment-N.md instead")
    return sorted(set(e)), True


def check_theory_run(cycles):
    run, e = 0, []
    for c in sorted(cycles, key=lambda c: (str(c.get("registered", "")), c["_dir"].name)):
        run = run + 1 if c.get("evidence_class") == "mathematical" else 0
        if run > MAX_THEORY_RUN:
            e.append(f"{c['_dir'].name}: more than {MAX_THEORY_RUN} mathematical cycles in a row without observable evidence")
    return e


def owner(root):
    f = root / OWNER_FILE
    if not f.exists():
        return None
    o = json.loads(f.read_text())
    return {k: (v.lower() if isinstance(v, str) else v) for k, v in o.items()}


def check_base(base, root):
    """Protected files need sign-off; owner paths need the owner's commits."""
    e = []
    if not base or set(base) == {"0"} or git("cat-file", "-e", base + "^{commit}", root=root)[0] != 0:
        return e, False
    def commits(path):
        rc, out = git("log", "--format=%H%x00%ae%x00%ce%x00%B%x01", f"{base}..HEAD", "--", path, root=root)
        return [x.lstrip("\n").split("\x00", 3) for x in out.split("\x01") if x.strip()]
    for p in PROTECTED:
        if git("diff", "--quiet", base, "HEAD", "--", p, root=root)[0] != 0:
            if not all(TRAILER in c[3] for c in commits(p)):
                e.append(f"{p} changed without a '{TRAILER}' trailer")
    # The owner rule is read from the base revision, so a branch cannot change its own judge.
    rc, base_owner = git("show", f"{base}:{OWNER_FILE}", root=root)
    o = json.loads(base_owner) if rc == 0 else None
    if o:
        want_a = o["author_email"].lower()
        want_c = (o.get("committer_email") or "").lower()
        for p in OWNER_PATHS:
            if git("cat-file", "-e", f"{base}:{p}", root=root)[0] != 0:
                continue  # introduced by this change: Don reviews it in the pull request
            for h, ae, ce, _ in commits(p):
                if ae.lower() != want_a or (want_c and ce.lower() != want_c):
                    how = f"author {ae}" + (f", committer {ce}" if want_c else "")
                    e.append(f"{p} changed in {h[:7]} by {how}; only the owner may change it"
                             + (" (via the GitHub website)" if want_c else ""))
    return e, True


def run_checks(root, base=None):
    errs, unverified = [], []
    qtext = (root / QUEUE).read_text() if (root / QUEUE).exists() else ""
    if not qtext:
        errs.append(f"{QUEUE} is missing")
    rows, e = parse_queue(qtext); errs += e
    cycles, e = load_cycles(root); errs += e
    mf = root / "data_manifest/MANIFEST.json"
    manifest = {x["path"] for x in json.loads(mf.read_text())} if mf.exists() else set()
    for c in cycles:
        ce = check_cycle(c, rows, manifest, root)
        errs += ce
        if c["_close"] and not ce:
            errs += check_close(c, root)
        oe, ok = check_order(c, root); errs += oe
        if not ok:
            unverified.append(f"{c['_dir'].name}: commit order not verified (shallow clone)")
    open_cycles = [c for c in cycles if not c["_close"]]
    act = active_item(rows, cycles)
    if len(open_cycles) > 1:
        errs.append("more than one open cycle: " + ", ".join(c["_dir"].name for c in open_cycles))
    for c in open_cycles:
        if act is None or c.get("queue_item") != act["id"]:
            errs.append(f"{c['_dir'].name}: open cycle is not for the active queue item "
                        f"({act['id'] if act else 'none: queue has no approved work'})")
    errs += check_theory_run(cycles)
    if base is not None:
        be, ok = check_base(base, root); errs += be
        if not ok:
            unverified.append("protected-file check skipped (no usable base revision)")
    return errs, unverified, rows, cycles, act


def cmd_status(root):
    errs, unv, rows, cycles, act = run_checks(root)
    print("== Research queue ==")
    if act is None:
        print("No approved work remains. STOP: new authorisation is required (ECP 11.5(3)).")
        print("Allowed now: add up to 3 proposals to docs/PROPOSALS.md for Don. Nothing else.")
    else:
        print(f"ACTIVE  {act['id']}  [{act['evidence']}, BRIEF {act['dep']}]  {act['item']}")
        print(f"        decision it informs: {act['decision']}")
        oc = [c for c in cycles if not c["_close"] and c.get("queue_item") == act["id"]]
        if not oc:
            print("        next step: register cycles/<ID>/cycle.json (copy cycles/TEMPLATE) and commit it before any result")
        else:
            print(f"        open cycle: {oc[0]['_dir'].name}; next step: run it, commit results, then close.json and the Ledger row")
        done = {c.get("queue_item") for c in cycles if completes(c)}
        later = [r for r in rows if r["status"] == "approved" and r["id"] not in done and r["id"] != act["id"]]
        print("THEN    " + (", ".join(r["id"] for r in later) if later else "(nothing approved after this)"))
    props = [r["id"] for r in rows if r["status"] == "proposed"]
    pf = root / "docs/PROPOSALS.md"
    n_prop = len(re.findall(r"^\|\s*P\d+", pf.read_text(), re.M)) if pf.exists() else 0
    print("WAITING FOR DON  " + (", ".join(props) if props else "(no proposed queue rows)")
          + f"; {n_prop} agent proposal(s) in docs/PROPOSALS.md")
    use = {}
    for c in cycles:
        for p in c.get("data", []):
            use[p] = use.get(p, 0) + 1
    for p, n in sorted(use.items()):
        print(f"DATA    {p}: used by {n} harness cycle(s)")
    for x in errs:
        print("VIOLATION  " + x)
    return 2 if errs else 0


def cmd_check(root, strict, base):
    errs, unv, *_ = run_checks(root, base)
    for x in unv:
        print("UNVERIFIED  " + x)
    for x in errs:
        print("VIOLATION  " + x)
    if errs:
        return 2
    if strict and unv:
        return 3
    print("harness: pass")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "check"])
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--base", default=None)
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    r = Path(a.root).resolve()
    sys.exit(cmd_status(r) if a.cmd == "status" else cmd_check(r, a.strict, a.base))
