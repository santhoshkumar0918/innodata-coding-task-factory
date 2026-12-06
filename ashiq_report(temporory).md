# Ashiq Report (Temporary) — Submission Summary & PPT Handover

Complete handover report containing exact `runs/submission_5/` validation metrics (for PPT Pages 2, 4, 6, 8, 9), deliverable archive details, and the full summary of Work Order 2 improvements.

---

## Part 1 — Exact Metrics & Deliverables for Slides (Pages 2, 4, 6, 8, 9)

### Deliverable Package
- **Local zip archive (gitignored under `runs/`):** `runs/submission_5_deliverable.zip` (`1.56 MB`)
  - Includes `submission_5/{tasks, evidence, full_val, REPORT.md, run_summary.json, proposals.json, selected_proposals.json, rejected_candidates.json, novelty_corpus.json, llm_cache}` (`120` cached JSON files in `llm_cache/`).
- **Source files:**
  - `runs/submission_5/REPORT.md`
  - `runs/submission_5/run_summary.json`
  - `runs/submission_5/rejected_candidates.json`
  - `MANUAL_INTERVENTIONS.md`

### Exact Run & Validation Metrics
- **Target repo & commit:** `pallets/click` tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), upstream check SHA `08b803cf32ceb2ae6a772c62d5da42757a897d44`
- **Models used:** `propose = author = JUDGE_MODEL = SOLVER_MODEL = gemini-flash-lite-latest` (2-key rotation active in `.env`: `2` unique keys loaded in `OpenAIChatBackend`, `0` `503` drops during the run)
- **Toolchain versions:** Harbor `0.25.0`, `Docker version 29.9.0, build f415da838b`
- **Manual fixes in `runs/submission_5/`:** **0 manual fixes** (`None` — recorded in `MANUAL_INTERVENTIONS.md`; historical `runs/final_5/` preserved untouched)
- **Funnel & rejection counts:**
  - `20` initial proposals (`+2` refill rounds for `validation_semantics`)
  - Stage 4 rejections: **`4`** rejected (`4` by `G8_variation`, `0` by initial Stage 4 `G7`)
  - `17` authored/evaluated candidate entries across fallbacks (`4` authoring patch/schema failures)
  - **`5/5` variation buckets passed Stage 6 autonomously (`G1_nop=0.0`, `G2_oracle=1.0`, `G7_behavioral=PASS`)**
- **Strict full-validation metrics across the 5 submitted tasks (`G1–G8c`):**
  - `G1_nop` (`0.0` + failure classification): **5/5 PASS**
  - `G2_oracle` (`1.0` + all 2,434 regressions): **5/5 PASS**
  - `G5_flakiness` (`3x` nop & oracle repeat): **5/5 PASS**
  - `G6_hygiene` (leakage, Dockerfile, offline network ban): **5/5 PASS**
  - `G7_behavioral` (`fail_to_pass` fails `0/6` on `origin/main` and `8.5.1` inside Docker): **5/5 PASS**
  - `harbor lint`: **0 schema/metadata errors** across all 5 tasks (only `[shared-verifier]` notice)
  - **AST G3 Mutation (`7` operators, threshold `70%`):** **`33.3%–80.0%`**, **average `63%`** (`2/5` cleared strict `>=70%`: `default-map-file-loader` `80%`, `table-output-formatter` `73%`; other 3 scored `67%`, `60%`, `33%`)
  - **Real LLM G4 Judge (`gemini-flash-lite-latest`):** **5/5 LLM-judged** (`judge_independent_of_author=false` warning logged), **`2/5` PASS** (`command-alias-resolution`, `context-parameter-source-chaining`; `3/5` flagged minor spec/test coverage gaps)
  - **G8b Solvability (`K=2` spec-only attempts):** `2/2` on 3 tasks (`context-parameter-source-chaining`, `table-output-formatter`, `file-permission-mode-validation`), `1/2` on `default-map-file-loader`, `0/2` on `command-alias-resolution`
  - **G8c Alternative Solution:** **2/5 PASS** with alternate architectures (`table-output-formatter` 154 lines, `file-permission-mode-validation` 76 lines); `1` `WARN (over-spec)`; `2` `WARN (patch/gen)`

### Per-Task Scorecard (`runs/submission_5/full_val/*/evidence.json`)

| Task | Bucket | G1 nop | G2 oracle | G3 AST Mut | G4 Judge | G5 3x | G6 Hygiene | G7 Behavioral | G8b Solvability | G8c Alt Solution |
|---|---|---|---|---|---|---|---|---|---|---|
| `command-alias-resolution` | `new_rule` | `0.0` PASS | `1.0` PASS | `10/15` (`67%`) FAIL | **PASS** | `3x` PASS | PASS | PASS (`0/6`) | `0/2` (`unsolvable`) WARN | WARN (`over-spec`) |
| `context-parameter-source-chaining` | `feature_interaction` | `0.0` PASS | `1.0` PASS | `9/15` (`60%`) FAIL | **PASS** | `3x` PASS | PASS | PASS (`0/6`) | `2/2` (`100%` balanced) | WARN (`patch/gen`) |
| `table-output-formatter` | `output_formatting` | `0.0` PASS | `1.0` PASS | **`11/15` (`73%`) PASS** | FAIL (R4 `hasattr` check) | `3x` PASS | PASS | PASS (`0/6`) | `2/2` (`100%` balanced) | **PASS** (`154` lines) |
| `file-permission-mode-validation` | `validation_semantics` | `0.0` PASS | `1.0` PASS | `5/15` (`33%`) FAIL | FAIL (R2 `__init__` untested) | `3x` PASS | PASS | PASS (`0/6`) | `2/2` (`100%` balanced) | **PASS** (`76` lines) |
| `default-map-file-loader` | `config_defaults` | `0.0` PASS | `1.0` PASS | **`12/15` (`80%`) PASS** | FAIL (R2/R3 edge cases) | `3x` PASS | PASS | PASS (`0/6`) | `1/2` (`50%` balanced) | WARN (`patch/gen`) |

### TUI Screenshot Command (Page 6)
Run locally to capture live terminal PNG screenshots (current TUI displays `valid 0/21 · buckets 5/5 · mut 63% · rej 4` and per-task `G1`–`G4` gate badges matching the exact `G4` `2/5` / `G3` `63%` results above):

```bash
.venv/bin/factory tui --out runs/submission_5
# or single snapshot dump:
.venv/bin/factory tui --out runs/submission_5 --once
```

---

## Part 2 — Complete Summary of Additions & Improvements

### 1. Phase A — Reliability, Role Configs & Evidence Discovery
- **Role-based LLM client & failover (`src/task_factory/llm/client.py`):**
  - Added per-role env configuration: `PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`, falling back to `OPENAI_*` / `MODEL_NAME`.
  - Added multi-key rotation (comma-separated keys in `OPENAI_API_KEY` or `OPENAI_API_KEYS`), capped backoff (`min(25, 4*(attempt+1))`, `max(6, keys*3)` attempts) on `429`, `503`, timeouts, and connection errors.
  - Added `FALLBACK_*` multi-provider failover chain logging which provider/model answered, `LLM_TIMEOUT_SEC` (`120.0s`), and `model_family()` detection.
  - Wired `--strict-judge` into `src/task_factory/cli.py` to warn by default when `JUDGE_MODEL` shares the author family and fail closed when `--strict-judge` is set.
- **Unified evidence discovery (`src/task_factory/report/evidence.py`, `src/task_factory/tui.py`):**
  - Added `discover_evidence_files()` preferring `full_val/<task>/evidence.json` over initial `evidence/*.json`, plus `task.toml` `[metadata].category` bucket fallback.

### 2. Phase B — New & Upgraded Quality Gates (`G1`, `G3`, `G6`, `G7`, `G8b`, `G8c`)
- **G1 Failure-Reason Gate (`src/task_factory/harness/runner.py`):**
  - `classify_nop_failure_reasons()` parses JUnit XML & pytest stdout on `nop`, classifying failures into `assertion_error`, `missing_attribute_or_option` (including per-test `ImportError: cannot import name ... from 'click...'` & `JSONDecodeError` when `errors == 0`), and rejecting `SyntaxError`, `ModuleNotFoundError`, collection errors, and fixture errors.
- **G3 AST Mutation Upgrade (`src/task_factory/gates/mutation.py`):**
  - Upgraded from single-line regex swaps to 7 diff-scoped Python AST operators (`cmp_flip`, `bool_negate`, `bool_op_swap`, `return_none`, `const_delta`, `stmt_delete`, `arg_drop`) with invalid/equivalent mutant filtering, 15s per-mutant Docker timeout, `0.70` threshold, and `(file, line, operator)` surviving-mutant logging.
- **G6 Offline Network Hygiene (`src/task_factory/gates/hygiene.py`):**
  - Added static network API ban blocking `requests`, `httpx`, `aiohttp`, `urllib.request`, `http.client`, `urlopen`, and `socket` calls in `tests/test_feature.py`, while allowing legitimate public `def` signatures & docstrings in `instruction.md`.
- **G7 Behavioral Novelty (`src/task_factory/propose/guards.py`):**
  - Added `check_behavioral_novelty()` & `resolve_upstream_behavioral_refs()` running `fail_to_pass` tests in Docker against both `origin/main` and latest release tag (`8.5.1`), rejecting already-passing features (`--skip-behavioral-novelty`, `--repo` flags in `validate`).
- **G8b Solvability & G8c Alternative Solution (`src/task_factory/gates/solvability.py`):**
  - Added `check_solvability_gate()` (`--with-solvability`, `--solvability-k`, `--strict-solvability`) scoring K spec-only solver attempts inside Docker and flagging `unsolvable` (`0/K`) or `trivial` (`K/K` `<= 6` diff lines).
  - Added `check_alternative_solution_gate()` (`--with-alt-solution`, `--strict-alt-solution`) prompting for a structurally different spec-only design, applying edits in Docker, and reporting failing test names/reasons when over-specified.
  - Added AST context slicing (`_extract_relevant_context`) for large files and `FileEdit` key-alias coercion (`file` -> `path`, `new_text` -> `replace`).

### 3. Pipeline Authoring, Refill & Packaging Improvements
- **Uncovered-Bucket Refill & Fallbacks (`src/task_factory/propose/proposer.py`, `src/task_factory/cli.py`):** Added targeted refill rounds when initial bucket candidates exhaust and `--resume` skipping of previously failed evidence entries.
- **Authoring & Repair Excerpts (`src/task_factory/author/author.py`):** Added `click.Parameter` / `--help` option guards, no backward-compat-only test rule, `exceptions.py` tail ordering hint, and `_extract_failure_excerpt()` stripping pytest `.` progress lines plus normalizing volatile timing (`in X.XXs`) and temp-dir paths.
- **One-Page Scorecard & Task Metadata (`src/task_factory/report/evidence.py`, `src/task_factory/harbor/package.py`):** Upgraded `REPORT.md` to include pipeline funnel, per-task `G1–G8c` matrix, surviving AST mutants, `G8c` warnings, models, usage, and Harbor/Docker versions; added `difficulty`, `category`, and `tags` to `task.toml`.
- **Offline Demo, Docs & Hygiene Checks:** Added `scripts/demo.sh`, updated `README.md`, `TECH_DOC.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md`, `MANUAL_INTERVENTIONS.md`, `.workflows/ANCHOR.md`, and `REPORT_TO_HUMAN.md`.
- **Replay & Fresh-Clone Results:** Fresh-clone install (`git clone .` -> `venv` -> `requirements.lock` -> `pytest -q`) passed `79/79` in `5.18s` (prior to adding final excerpt normalization test); offline `--replay runs/submission_5/llm_cache` hit `ReplayMiss` at `env-prefix-override` `retry 2/2` due to pre-fix volatile Docker `pytest` durations in cached logs (normalized for future runs in `author.py` and documented in `OPEN_QUESTIONS.md`).
- **Verified Quality Checks:** `.venv/bin/ruff check src tests` (`All checks passed!`), `.venv/bin/mypy src` (`Success: no issues found in 28 source files`), `.venv/bin/pytest -v` (`80 passed in 5.57s`), secret history scan (`NO_SECRETS_IN_GIT_HISTORY`).
