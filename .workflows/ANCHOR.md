# ANCHOR — Current Project State

> This file is state, not rules. Workflow rules and routing live in `.workflows/AGENTS.md` and `agents.md`.
> Update this file as meaningful chunks complete so a fresh agent can resume from it alone.

**Last updated:** 2026-12-04 23:12 IST — **Work Order 2 Phases A, B, and D (core code, gates, scorecard, metadata, demo script, docs) COMPLETE and passing `ruff`, `mypy`, and `pytest` (`78/78`). Phase C (`runs/submission_5/`) paused mid-run after `1/5` validated (`custom-type-range-validation`) due to Google AI Studio `503` bursts on single-key free tier.**

## Read this first

1. `.workflows/ANCHOR.md` — this state file.
2. `.workflows/AGENTS.md` — workflow routing, ownership, closing sequence.
3. `MANUAL_INTERVENTIONS.md` — zero manual edits log (`runs/submission_5` has 0 manual edits; `runs/final_5` preserved intact).
4. `TECH_DOC.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md` — updated design, gates (`G0`–`G8c`), and offline mitigations.

Then run `git log --oneline -15` and `git status --short` before trusting any claim.

## Completed in Work Order 2

- **Phase A (Reliability & Reporting):**
  - `llm/client.py`: role-based configs (`PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`), `FALLBACK_*` provider chain failover, key rotation + capped backoff (`max(6, keys*3)`), per-call timeout (`LLM_TIMEOUT_SEC`), and `model_family()`.
  - `report/evidence.py`, `tui.py`, `cli.py`: `discover_evidence_files()` preferring `full_val/<task>/evidence.json` over `evidence/*.json`; `--strict-judge` failing closed when judge shares author family.
- **Phase B (Quality Gates):**
  - `harness/runner.py` (`G1`): `classify_nop_failure_reasons()` classifies `nop` failures and rejects `ImportError`/`SyntaxError`/fixture errors.
  - `gates/mutation.py` (`G3`): upgraded to 7 diff-scoped AST operators (`cmp_flip`, `bool_negate`, `bool_op_swap`, `return_none`, `const_delta`, `stmt_delete`, `arg_drop`) with invalid/equivalent filtering and surviving-mutant reporting.
  - `propose/guards.py` (`G7`): added `check_behavioral_novelty()` executing `fail_to_pass` tests in Docker against `origin/main` and latest release tag.
  - `gates/solvability.py` (`G8b`, `G8c`): added K-attempt independent solver solvability gate (`--with-solvability`, `--solvability-k`, `--strict-solvability`) and alternative-solution over-specification detector (`--with-alt-solution`, `--strict-alt-solution`) using AST-sliced source context.
  - Phase B end-to-end check on `runs/final_5/tasks/group-command-alias-interaction` ran `G1` (`missing_attribute_or_option=7`), `G2`, `G4` (flagged under-specified help format), `G6`, `G7_behavioral` (`0/7` on `origin/main` & `8.5.1`), `G3` (`10/15`, reporting surviving AST mutants), and `G8b` (leading to the AST-slicing context fix verified in unit tests).
- **Phase D (Scorecard, Metadata, Hygiene, Docs):**
  - `report/evidence.py`: upgraded `REPORT.md` top section to one-page scorecard funnel + per-task table across `G1`–`G8c`, surviving mutants, cost/usage, Harbor/Docker versions.
  - `harbor/package.py`: added `difficulty`, `category`, and `tags` metadata to `task.toml` validated against `TaskConfig`.
  - `gates/hygiene.py` (`G6`): added static ban rejecting network APIs (`requests`, `httpx`, `aiohttp`, `urllib.request`, `http.client`, `socket`) in `tests/test_feature.py`.
  - `scripts/demo.sh`, `README.md`, `TECH_DOC.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md`: updated docs and added 1-command offline replay script.

## Next task (Tomorrow)

1. Optionally set a second rotated key in `.env` (`OPENAI_API_KEYS=key1,key2`) and `JUDGE_MODEL` / `SOLVER_MODEL` from a different model family.
2. Resume `runs/submission_5` to finish the remaining 4 buckets cleanly with zero manual edits:
   ```bash
   .venv/bin/factory run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
     --n 5 --seed 42 --out runs/submission_5 \
     --pytest-bin "$(pwd)/repos/.click-venv/bin/pytest" \
     --harbor-bin "$(pwd)/.venv/bin/harbor" --resume
   ```
3. Run full `G1`–`G8c` validation, `harbor tasks check`, offline `--replay` check in a temp clone, `factory report --out runs/submission_5`, and write final `REPORT_TO_HUMAN.md`.

## Resume checklist

```bash
git log --oneline -15
git status --short
.venv/bin/ruff check src tests
.venv/bin/mypy src
.venv/bin/pytest -q
```
