---
name: git-commit-hygiene
description: Atomic commit rules, scopes, secret/artifact exclusion, and ANCHOR.md state-commit sequence.
---

# Git Commit Hygiene

1. **Approval required:** Never commit without an explicit `Verdict: approved` from `code-review-agent` in the current session.
2. **Message format:** `<scope>: <what changed>`
   - Allowed scopes: `harness`, `pipeline`, `gates`, `cli`, `docs`, `workflow`.
3. **Exclusion check:** Run `git status --short` and `git diff --cached --stat`. Never stage `.env*`, API keys, `.venv/`, `repos/`, `runs/`, `jobs/`, `mutants/`, or `*.db`/`*.sqlite`.
4. **Combine `ANCHOR.md` with the final phase commit:**
   - Update `.workflows/ANCHOR.md` before committing the final code change of a phase, and stage it together with that commit (never a separate `docs(anchor)` commit).
5. **Never push** unless the user explicitly asks.
