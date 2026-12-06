# ANCHOR — Current Project State

> This file is state, not rules. Workflow rules and routing live in `.workflows/AGENTS.md` and `agents.md`.
> Update this file as meaningful chunks complete so a fresh agent can resume from it alone.

**Last updated:** 2026-12-06 12:20 IST — **Work Order 2 COMPLETE (Phases A–D implemented, 5/5 Stage 6 + full G1–G8c Docker validation executed on `runs/submission_5` with 0 manual edits, `ruff` + `mypy` + `pytest -v` 80/80 green, fresh-clone install verified, `REPORT_TO_HUMAN.md` written).**

## Read this first

1. `.workflows/ANCHOR.md` — this state file.
2. `REPORT_TO_HUMAN.md` — full Work Order 2 completion & honest scorecard summary.
3. `MANUAL_INTERVENTIONS.md` — `None` (`0` manual edits on `runs/submission_5/*`; `runs/final_5/` untouched).
4. `TECH_DOC.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md` — updated gates (`G0`–`G8c`), offline mitigations, and replay timing note.

## Completed in Work Order 2

- **Phase A (Reliability & Reporting):** Multi-key rotation + `FALLBACK_*` failover + `LLM_TIMEOUT_SEC` + role configs (`PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`), `discover_evidence_files()` preferring `full_val/<task>/evidence.json`, `--strict-judge`.
- **Phase B (Quality Gates):** `G1` failure classification (per-test missing Click symbol import + `JSONDecodeError` allowed when `errors==0`; collection/syntax/fixture/module errors rejected), `G3` 7-operator AST mutation with equivalent/invalid filtering and surviving-mutant output, `G7` behavioral novelty inside Docker against `origin/main` & `8.5.1`, `G8b` solvability (`K` attempts), and `G8c` alternative-solution check with `FileEdit` key-alias coercion.
- **Phase C (`runs/submission_5` Clean Automated Run):**
  - 2-key rotation cleared all earlier `503` drops; `factory run` + `--resume` + missing-bucket refill produced **5/5** distinct tasks across all 5 buckets with **0 manual edits** (`command-alias-resolution`, `context-parameter-source-chaining`, `table-output-formatter`, `file-permission-mode-validation`, `default-map-file-loader`).
  - Full `factory validate --with-mutation --with-flakiness --with-solvability --solvability-k 2 --with-alt-solution` ran across all 5 tasks into `runs/submission_5/full_val/*`.
  - `harbor lint` passed schema/metadata on all 5 tasks (`[shared-verifier]` notice only).
  - Offline `--replay` ran deterministically until `env-prefix-override` `retry 2/2` (`ReplayMiss` from volatile Docker `pytest` elapsed timing in prior recording — normalized in `author.py` for future runs and documented in `OPEN_QUESTIONS.md`).
- **Phase D (Scorecard, Metadata, Security Sweep & Docs):**
  - One-page scorecard in `runs/submission_5/REPORT.md` + `factory tui --out runs/submission_5 --once`, `difficulty`/`category`/`tags` metadata in `task.toml`, static `G6_hygiene` network API ban, `scripts/demo.sh`, security history sweep (0 secrets), updated docs, fresh-clone install verification (`79/79` at check time; `80/80` after timing-excerpt fix).

## Resume checklist

```bash
git log --oneline -20
git status --short
.venv/bin/ruff check src tests
.venv/bin/mypy src
.venv/bin/pytest -v
```
