#!/usr/bin/env python3
"""Tests for harness/check.py. Each builds a throwaway git repository. Run: python3 harness/tests.py"""
import json, os, subprocess, sys, tempfile, hashlib
from pathlib import Path

CHECK = Path(__file__).resolve().parent / "check.py"
QHEAD = "| ID | Status | Evidence | BRIEF dep | Holdout | Item | Decision it informs |\n|---|---|---|---|---|---|---|\n"


def sh(root, *a):
    subprocess.run(a, cwd=root, check=True, capture_output=True)


OWNER = "don@example.com"
WEB = "noreply@github.com"


def commit(root, msg, author="agent@example.com", committer=None):
    sh(root, "git", "add", "-A")
    env = dict(os.environ, GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL=author,
               GIT_COMMITTER_NAME="c", GIT_COMMITTER_EMAIL=committer or author)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", msg], cwd=root, check=True,
                   capture_output=True, env=env)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()


def queue(root, rows):
    (root / "docs/QUEUE.md").write_text(QHEAD + "".join(f"| {r} |\n" for r in rows))


def repo(rows=("Q001 | approved | empirical | D/RD05 | no | item one | gate 1",)):
    root = Path(tempfile.mkdtemp())
    sh(root, "git", "init", "-q")
    for d in ("docs", "cycles", "data_manifest"):
        (root / d).mkdir()
    (root / "data_manifest/MANIFEST.json").write_text(json.dumps([{"path": "dev.parquet"}]))
    (root / "docs/LEDGER.md").write_text("| ID | H |\n|---|---|\n")
    (root / "docs/BRIEF.md").write_text("brief\n")
    (root / "harness").mkdir()
    (root / "harness/OWNER.json").write_text(json.dumps({"author_email": OWNER, "committer_email": WEB}))
    queue(root, rows)
    commit(root, "init")
    return root


def cycle(root, cid="X1", **kw):
    d = root / "cycles" / cid
    d.mkdir(parents=True, exist_ok=True)
    (root / f"docs/{cid}-spec.md").write_text("spec\n")
    c = dict(id=cid, queue_item="Q001", registered="2026-12-02", brief_dependency="D/RD05",
             evidence_class="empirical", decision_at_stake="x", if_supported="go on", if_disproved="stop",
             competing_explanations=["luck"], data=["dev.parquet"], uses_holdout=False, variants=["V1"],
             budget={"cpu_seconds": 60}, spec=f"docs/{cid}-spec.md",
             decision_rule=dict(results_file=f"cycles/{cid}/results.json",
                                supported_if=dict(key="primary.ci_low", op=">", value=0),
                                disproved_if=dict(key="primary.ci_high", op="<", value=0),
                                controls=[dict(role="positive", key="controls.planted_recovered", op=">=", value=0.9),
                                          dict(role="negative", key="controls.null_hit_rate", op="<=", value=0.075),
                                          dict(role="cross_check", key="controls.route_gap", op="<=", value=0.01)]))
    code = d / "analyse.py"
    if not code.exists():
        code.write_text("print('analysis')\n")
    c["analysis_code"] = {f"cycles/{cid}/analyse.py": hashlib.sha256(code.read_bytes()).hexdigest()}
    c.update(kw)
    (d / "cycle.json").write_text(json.dumps(c))
    return d


def results(d, lo, hi, planted=1.0, null=0.05, gap=0.0):
    (d / "results.json").write_text(json.dumps({"primary": {"ci_low": lo, "ci_high": hi},
        "controls": {"planted_recovered": planted, "null_hit_rate": null, "route_gap": gap}}))


def close(root, d, verdict, lid="L90", **kw):
    (d / "close.json").write_text(json.dumps(dict(verdict=verdict, ledger_id=lid, **kw)))
    with open(root / "docs/LEDGER.md", "a") as f:
        f.write(f"| {lid} | {d.name} |\n")


def run(root, *extra):
    r = subprocess.run([sys.executable, str(CHECK), "check", "--strict", "--root", str(root), *extra],
                       capture_output=True, text=True)
    return r.returncode, r.stdout


def expect(name, root, code, needle="", *extra):
    rc, out = run(root, *extra)
    ok = rc == code and needle in out
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"\n      rc={rc} out={out!r}"))
    return ok


def t_valid_full_cycle():
    r = repo(); d = cycle(r); commit(r, "register")
    results(d, 0.1, 0.3); commit(r, "results")
    close(r, d, "supported within scope"); commit(r, "close")
    return expect("valid cycle passes", r, 0, "pass")

def t_empirical_needs_controls():
    r = repo(); d = cycle(r); c = json.loads((d / "cycle.json").read_text())
    c["decision_rule"].pop("controls"); (d / "cycle.json").write_text(json.dumps(c)); commit(r, "register")
    return expect("empirical cycle without positive/negative/cross-check controls rejected", r, 2, "needs decision_rule.controls")

def t_failed_control_blocks_verdict():
    ok = True
    for name, kw in (("planted effect not recovered", dict(planted=0.4)), ("null not clean", dict(null=0.2)),
                     ("routes disagree", dict(gap=0.08))):
        r = repo(); d = cycle(r); commit(r, "register")
        results(d, 0.1, 0.3, **kw); commit(r, "results")
        close(r, d, "supported within scope"); commit(r, "close")
        ok &= expect(f"'supported' rejected when a control fails ({name})", r, 2, "a registered control failed")
    return ok

def t_failed_control_defective_accepted():
    r = repo(); d = cycle(r); commit(r, "register")
    results(d, 0.1, 0.3, planted=0.4); commit(r, "results")
    close(r, d, "implementation defective", reason="positive control failed"); commit(r, "close")
    return expect("failed control closed as implementation defective passes", r, 0, "pass")

def t_off_queue():
    r = repo(); cycle(r, queue_item="Q009"); commit(r, "register")
    return expect("off-queue cycle rejected", r, 2, "off-queue")

def t_not_approved():
    r = repo(("Q001 | proposed | empirical | D/RD05 | no | item | gate",)); cycle(r); commit(r, "register")
    return expect("unapproved item rejected", r, 2, "not approved by Don")

def t_results_with_registration():
    r = repo(); d = cycle(r); results(d, 0.1, 0.3); commit(r, "both at once")
    return expect("results committed with registration rejected", r, 2, "pre-registration broken")

def t_spec_edited_after_results():
    r = repo(); d = cycle(r); commit(r, "register"); results(d, -0.1, 0.3); commit(r, "results")
    c = json.loads((d / "cycle.json").read_text()); c["decision_rule"]["supported_if"]["value"] = -1
    (d / "cycle.json").write_text(json.dumps(c)); commit(r, "tune threshold")
    return expect("registration edited after results rejected", r, 2, "changed at or after results")

def t_verdict_mismatch():
    r = repo(); d = cycle(r); commit(r, "register"); results(d, -0.1, 0.3); commit(r, "results")
    close(r, d, "supported within scope"); commit(r, "close")
    return expect("optimistic verdict rejected", r, 2, "rule gives 'inconclusive'")

def t_same_action():
    r = repo(); cycle(r, if_supported="continue", if_disproved="Continue"); commit(r, "register")
    return expect("cycle that decides nothing rejected", r, 2, "decides nothing")

def t_too_many_variants():
    r = repo(); cycle(r, variants=["a", "b", "c", "d"]); commit(r, "register")
    return expect("more than 3 variants rejected", r, 2, "variants allowed")

def t_theory_run():
    rows = [f"Q00{i} | approved | mathematical | A/RD08 | no | toy {i} | gate 1" for i in (1, 2, 3)]
    r = repo(rows)
    for i in (1, 2, 3):
        d = cycle(r, f"G{i}", queue_item=f"Q00{i}", evidence_class="mathematical", evidence_bridge="dev.parquet",
                  registered=f"2026-12-0{i}", decision_rule=None, data=[])
        commit(r, f"register G{i}")
        if i < 3:
            close(r, d, "inconclusive", lid=f"L9{i}"); commit(r, f"close G{i}")
    return expect("third theory cycle in a row rejected", r, 2, "mathematical cycles in a row")

def t_math_needs_bridge():
    r = repo(("Q001 | approved | mathematical | A/RD08 | no | toy | gate 1",))
    cycle(r, evidence_class="mathematical", decision_rule=None, data=[]); commit(r, "register")
    return expect("theory without evidence bridge rejected", r, 2, "evidence_bridge")

def t_holdout_unauthorised():
    r = repo(); cycle(r, uses_holdout=True, frozen_code={}); commit(r, "register")
    return expect("unauthorised holdout use rejected", r, 2, "does not authorise")

def t_holdout_code_changed():
    r = repo(("Q001 | approved | empirical | D/RD05 | yes | item | gate 2",))
    (r / "run.py").write_text("v1\n")
    cycle(r, uses_holdout=True, frozen_code={"run.py": hashlib.sha256(b"v1\n").hexdigest()}); commit(r, "register")
    ok = expect("authorised holdout with frozen code passes", r, 0, "pass")
    (r / "run.py").write_text("v2\n"); commit(r, "edit code")
    return ok and expect("holdout code changed after freeze rejected", r, 2, "changed since it was frozen")

def t_analysis_code_required():
    r = repo(); cycle(r, analysis_code={}); commit(r, "register")
    return expect("empirical cycle without hashed analysis code rejected", r, 2, "must hash the code")

def t_analysis_code_changed():
    r = repo(); d = cycle(r); commit(r, "register")
    ok = expect("registered analysis code unchanged passes", r, 0, "pass")
    (d / "analyse.py").write_text("print('tuned')\n"); commit(r, "tweak analysis")
    return ok and expect("analysis code edited after registration rejected", r, 2, "changed since registration")

def t_data_not_in_manifest():
    r = repo(); cycle(r, data=["mystery.parquet"]); commit(r, "register")
    return expect("unpinned data rejected", r, 2, "not in data_manifest")

def t_wrong_item_order():
    r = repo(("Q001 | approved | empirical | D/RD05 | no | first | gate 1",
              "Q002 | approved | empirical | B/RD01 | no | second | gate 2"))
    cycle(r, queue_item="Q002"); commit(r, "register")
    return expect("skipping the queue order rejected", r, 2, "not for the active queue item")

def t_two_open():
    r = repo(); cycle(r, "X1"); cycle(r, "X2"); commit(r, "register two")
    return expect("two open cycles rejected", r, 2, "more than one open cycle")

def t_agent_self_approves():
    r = repo(("Q001 | approved | empirical | D/RD05 | no | first | gate 1",
              "Q002 | proposed | empirical | B/RD01 | no | second | gate 2"))
    base = commit(r, "base")
    queue(r, ("Q001 | approved | empirical | D/RD05 | no | first | gate 1",
              "Q002 | approved | empirical | B/RD01 | no | second | gate 2")); commit(r, "promote my own idea")
    return expect("agent editing the queue rejected", r, 2, "only the owner may change it", "--base", base)

def t_owner_email_outside_web():
    r = repo(("Q001 | proposed | empirical | D/RD05 | no | first | gate 1",)); base = commit(r, "base")
    queue(r, ("Q001 | approved | empirical | D/RD05 | no | first | gate 1",))
    commit(r, "approve", author=OWNER, committer=OWNER)
    return expect("owner email committed outside the website rejected", r, 2, "via the GitHub website", "--base", base)

def t_owner_web_edit():
    r = repo(("Q001 | proposed | empirical | D/RD05 | no | first | gate 1",)); base = commit(r, "base")
    queue(r, ("Q001 | approved | empirical | D/RD05 | no | first | gate 1",))
    commit(r, "approve", author=OWNER, committer=WEB)
    return expect("owner editing the queue on the website allowed", r, 0, "pass", "--base", base)

def t_agent_proposes():
    r = repo(); base = commit(r, "base")
    (r / "docs/PROPOSALS.md").write_text("| P001 | idea |\n"); commit(r, "propose")
    return expect("agent adding to PROPOSALS.md allowed", r, 0, "pass", "--base", base)

def t_checker_edit():
    r = repo(); (r / "harness/check.py").write_text("strict\n"); base = commit(r, "base")
    (r / "harness/check.py").write_text("lenient\n"); commit(r, "relax the checker")
    return expect("agent changing the checker rejected", r, 2, "harness changed", "--base", base)

def t_owner_file_hijack():
    r = repo(); base = commit(r, "base")
    (r / "harness/OWNER.json").write_text(json.dumps({"author_email": "agent@example.com"}))
    queue(r, ("Q001 | approved | empirical | D/RD05 | no | mine now | gate 1",)); commit(r, "make myself owner")
    return expect("agent rewriting OWNER.json gains nothing", r, 2, "docs/QUEUE.md changed", "--base", base)

def t_introduction_allowed():
    r = Path(tempfile.mkdtemp()); sh(r, "git", "init", "-q")
    (r / "README").write_text("x\n"); base = commit(r, "before harness")
    for d in ("docs", "cycles", "data_manifest", "harness"):
        (r / d).mkdir()
    (r / "data_manifest/MANIFEST.json").write_text("[]")
    (r / "harness/OWNER.json").write_text(json.dumps({"author_email": OWNER, "committer_email": WEB}))
    queue(r, ("Q001 | approved | engineering | C | no | recorder | gate 3",)); commit(r, "introduce harness")
    return expect("first introduction of the harness allowed (reviewed in the PR)", r, 0, "pass", "--base", base)

def t_engineering_live_data():
    r = repo(("Q001 | approved | engineering | C | no | recorder | gate 3",))
    cycle(r, evidence_class="engineering", data=["live:recorder"]); commit(r, "register")
    return expect("engineering cycle on live data allowed", r, 0, "pass")

def t_engineering_needs_rule():
    r = repo(("Q001 | approved | engineering | C | no | recorder | gate 3",))
    cycle(r, evidence_class="engineering", data=["live:recorder"], decision_rule=None); commit(r, "register")
    return expect("engineering cycle without computed rule rejected", r, 2, "needs a decision_rule")

def t_brief_edit():
    r = repo(); base = commit(r, "base"); (r / "docs/BRIEF.md").write_text("new objective\n"); commit(r, "tidy")
    return expect("unsigned BRIEF change rejected", r, 2, "docs/BRIEF.md changed", "--base", base)

def t_declared_needs_reason():
    r = repo(); d = cycle(r); commit(r, "register"); close(r, d, "data unavailable"); commit(r, "close")
    return expect("declared verdict without reason rejected", r, 2, "needs a written reason")

def t_defective_does_not_complete():
    r = repo(); d = cycle(r); commit(r, "register")
    close(r, d, "implementation defective", reason="unit bug"); commit(r, "close")
    cycle(r, "X1b"); commit(r, "re-register")
    return expect("defective run can be re-registered for the same item", r, 0, "pass")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("t_")]
    res = [t() for t in tests]
    print(f"{sum(res)}/{len(res)} passed")
    sys.exit(0 if all(res) else 1)
