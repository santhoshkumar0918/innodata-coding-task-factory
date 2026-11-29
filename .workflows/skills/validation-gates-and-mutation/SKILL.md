---
name: validation-gates-and-mutation
description: Fail-closed validation gates G0-G8, log inspection for nop/oracle, diff-scoped mutmut mutation testing, and evidence report generation.
---

# Validation Gates & Mutation Testing

Every gate writes a machine-readable JSON record into the task's evidence report. **Fail closed:** if any gate errors or cannot run, reject the candidate and log the reason.

## Gate checklist
- **G0 Baseline:** Full `click` suite passes 3x at `base_commit` (`pass_to_pass.json` populated; any flaky tests quarantined).
- **G1 Nop:** `harbor run -a nop` returns reward `0.0` **AND** log inspection proves all `pass_to_pass` regression tests passed while `fail_to_pass` feature tests failed.
- **G2 Oracle:** `harbor run -a oracle` returns reward `1.0` with all `fail_to_pass` and `pass_to_pass` tests passing.
- **G3 Mutation:** Run `mutmut` inside Docker scoped strictly to the lines/files touched by the reference diff. Reset `mutmut` cache between runs. Starting kill-rate threshold: **70%** of non-equivalent mutants.
- **G4 Spec-test alignment:** Second-model (different family) judge verifies every assertion in `fail_to_pass` is derivable from `instruction.md` and every numbered requirement has test coverage.
- **G5 Flakiness:** Repeat `nop` and `oracle` 3 times; outcomes must be 100% identical.
- **G6 Leakage & hygiene:** Scan `instruction.md` for reference code/test names; verify `Dockerfile` does not copy `tests/` or `solution/`; verify `network_mode = "none"` at test time.
- **G7 Novelty:** Upstream + base-commit code/changelog check passed.
- **G8 Variation:** Pairwise distinctness confirmed across the 5 selected tasks (different buckets, low spec similarity, disjoint feature tests).
