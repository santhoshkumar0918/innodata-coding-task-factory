---
name: git-commit-hygiene
description: Atomic commit rules, scopes, secret/artifact exclusion, and ANCHOR.md state-commit sequence.
---

# Git Commit Hygiene

1. **Approval required:** Never commit without an explicit `Verdict: approved` from `code-review-agent` in the current session.
2. **Message format:** `<scope>: <what changed>`
   - Allowed scopes: `harness`, `pipeline`, `gates`, `cli`, `docs`, `workflow`.
3. **Exclusion check:** Run `git status --short` and `git diff --cached --stat`. Never stage `.env*`, API keys, `.venv/`, `repos/`, `runs/`, `jobs/`, `mutants/`, or `*.db`/`*.sqlite`.
4. **Two-step closing:**
   - Commit the approved code/docs change.
   - Update `.workflows/ANCHOR.md` with the new commit hash and proof paths, verify with `code-review-agent`, and commit as `docs(anchor): record <task>`.
5. **Never push** unless the user explicitly asks.
