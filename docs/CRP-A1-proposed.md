# CRP amendment A1 — queue, registration and computed verdicts (PROPOSED)

2 Dec 2026. **Not in force until Don approves it.** Supplements CRP v1.0, ECP v1.0, BRIEF v1.1 and the 2 Dec operational gate. The master conjecture and all resource limits are unchanged.

## Why
Two failures alternated: drift (40 verdicts across eight branches in four days; GT-09 to GT-12 with no evidence bridge) and stalling (cycles ending in conclusions or blockers). Both come from one cause: the model chose what to do next, and the rules about that choice were prose that the model also judged. ECP 11.3–11.4 tells an agent to pick the highest-value proposition and never stop on an empty queue; CRP C06 says missing data must not end theoretical work. Followed faithfully, those produce adjacent theory. The 2 Dec gate then tells the agent to stop. A1 removes the choice from the agents.

## A1.1 The queue decides what is next
`docs/QUEUE.md` is the only source of next work. Only Don edits it, on the github.com website; the checker rejects any other commit to it, to `harness/` or to `.github/workflows/` (owner rule in `harness/OWNER.json`, read from the base branch so a branch cannot change its own judge). Agents work the first approved item without a closed cycle and may add up to three proposals to `docs/PROPOSALS.md`.

## A1.2 Changes to how existing rules are read
- **ECP 11.3 ("identify the highest-value unresolved proposition") and CRP C09:** the next action is the next approved queue item.
- **ECP 11.4 ("empty queues" are not a stopping point):** superseded. When no approved item remains, the agent stops under ECP 11.5(3), having added at most three proposals to `docs/PROPOSALS.md`.
- **CRP C06:** theoretical work while data is missing needs a queue item like any other work.
- **CRP C02:** diversity of disciplines is met across the queue, not inside one cycle.
- **CRP C01 and C10:** met by the registration fields below, not by a sentence in the checkpoint.

## A1.3 Registration is a file that a program checks
Every cycle starts with `cycles/<ID>/cycle.json`, committed before any result. It carries the six points of the 2 Dec gate: BRIEF dependency, decision at stake, competing explanations, data, what each outcome changes (the two must differ), budget and at most three variants. An engineering cycle (infrastructure) needs a computed pass/fail like an empirical one. A mathematical cycle must name the observable data that will test it, and no more than two may run in a row. Data must be pinned in the manifest. After results exist, the registration and spec are frozen; corrections go in `amendment-N.md`.

## A1.4 The verdict is computed
An empirical cycle registers a decision rule on named numbers in its results file. `harness/check.py` computes supported / disproved / inconclusive from the rule. The agent may declare one of the other three BRIEF verdicts (implementation defective, data unavailable, not accessible to us) with a written reason. Interpretation is written after the verdict and cannot change it.

## A1.5 Roles
- **Deterministic code** (`harness/check.py`, run locally and by GitHub on every push) is the only supervisor.
- **Claude and ChatGPT** each either execute the active item or replicate the other's result. A replication starts from the spec and data at a named commit, does not import the original code, and reports reproduced or not with the discrepancies. Neither agent assigns work to the other; an issue that requests work cites its queue ID.
- **Don** owns the queue, the protected documents and every programme-level conclusion.

## A1.6 Conclusions
A verdict closes a hypothesis within its scope. Statements about the programme or the master conjecture are made only at the BRIEF section 7 gates or the scoped stop rule, and only by Don.

## A1.7 What the harness does not do
- It checks form and order, not whether the science is sound. Soundness still depends on barrier checks and independent replication.
- On a free private GitHub repository it cannot block a push; it marks the commit failed and GitHub emails the owner. Blocking needs branch protection, which as far as I know is a paid feature for private repositories.
- **Identity.** Git author and committer emails are text that any program can set. ChatGPT's commits to this repository so far (38, 1–2 Dec) carry Don's email as both author and committer, so an email-only rule would let ChatGPT edit the queue. The checker therefore also requires the committer to be GitHub's website (`noreply@github.com`), which ChatGPT's commits so far have not been. This separates the two current routes; it is not proof of identity, because a tool working through Don's GitHub account could in principle commit through the same website route. Real separation needs ChatGPT to work under its own GitHub identity, or with read-only access.
- The `Don-approved:` line for BRIEF, CRP and ECP changes is a declaration, not a signature.
- Holdout protection is by declaration until the holdout is stored out of the agents' reach (QUEUE decision D2).
- It cannot make an edge exist. It makes each answer fast, scoped and hard to fudge.
