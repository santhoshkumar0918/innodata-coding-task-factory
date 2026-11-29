---
name: code-review-gate
description: Checklist for reviewing any diff in innodata-coding-task-factory before commit.
---

# Code Review Gate

Read `.workflows/AGENTS.md` (Section 2), `agents.md`, and `.workflows/ANCHOR.md` before reviewing.

## Pass order
1. **Ownership & Scope:** Changed files belong to the owning builder's paths; one logical change per diff.
2. **Non-negotiables:**
   - Features only (no bug-fix task logic).
   - Unmodified `base_commit` (`repos/click` untouched).
   - Fail-closed gates; untrusted generated code/tests run only inside Docker.
   - No `.env*` changes, no hardcoded keys, no secrets in logs/images/reports.
   - No fake success paths or hardcoded `reward.txt`.
3. **Verification evidence:** Exact command(s) run after the final edit and observed output reported.
4. **Tests:** New/changed runtime behaviour has unit tests covering happy path + at least one failure path.
5. **ANCHOR accuracy:** Commit hashes, file paths, and `In progress right now` match `git log` and `git status`.

## Verdict
Return the exact verdict block from `.workflows/agents/code-review-agent.md` (`Verdict: approved` or `Verdict: changes required`).
