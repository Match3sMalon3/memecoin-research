# For any agent working in this repository

1. First command of every session: `python3 harness/check.py status`. Work only on the ACTIVE item it prints. If it prints STOP, stop; you may add up to three proposals to `docs/PROPOSALS.md`.
2. Before every commit: `python3 harness/check.py check`. Do not commit on a violation; fix the cause, never the checker.
3. Do not edit `docs/QUEUE.md`, `harness/`, `.github/workflows/`, `docs/BRIEF.md`, `docs/CRP-v1.0.md` or `docs/ECP-v1.0.md`. Those are Don's; the checker rejects such commits.
4. Steps and file formats: `harness/README.md`.
