---
name: spec-first-feature-authoring
description: Workflow for proposing novel, varied pallets/click features and authoring instruction.md, fail_to_pass tests, and solve.sh spec-first without leakage.
---

# Spec-First Feature Authoring

## 1. Hard rules
- **New features or behaviour changes only.** Never propose bug fixes.
- **Not upstream:** Reject any candidate whose name, CLI flag, parameter, or behaviour already exists at `base_commit` or in upstream `pallets/click` (`main`/changelog/issues). Fail closed.
- **5 distinct variation buckets:** Select 5 tasks spanning distinct change types:
  1. New rule / option behaviour
  2. Interaction between existing features (e.g., groups, contexts, callbacks)
  3. Output / help / usage formatting behaviour
  4. Validation or error semantics
  5. Configuration / defaults / envvar handling

## 2. Spec-first authoring order
1. **Write `instruction.md` first:**
   - State numbered requirements (`R1`, `R2`, ...), exact public API names/signatures/flags, edge cases, and expected errors.
   - **Zero leakage:** Do not include reference implementation code, internal helper names, or test function names.
2. **Write `fail_to_pass` feature tests from `instruction.md` ONLY:**
   - Every numbered requirement maps to at least one test.
   - Assertions must test observable behaviour derivable from `instruction.md` (not private implementation details).
3. **Write the reference patch (`solution/solve.sh`):**
   - Implement cleanly on a fresh copy/worktree of `repos/click` at `base_commit`.
   - Generate unified diff (`git diff`) and apply via `git apply` in `solve.sh`.
   - Verify all `fail_to_pass` and `pass_to_pass` tests pass.
