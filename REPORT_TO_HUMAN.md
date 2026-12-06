# Work Order 2 — Report to Human

## 1. Phase Status

- **Phase A (Reliability & Reporting — P0): DONE**
  - `llm/client.py`: Role-based configuration (`PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`), multi-key rotation (`total_keys: 2`, `unique_keys: 2`), capped backoff (`max(6, keys*3)`), `LLM_TIMEOUT_SEC` (default `120s`), `FALLBACK_*` provider failover, and `model_family()` warning / `--strict-judge` fail-closed enforcement.
  - `report/evidence.py`, `tui.py`, `cli.py`: `discover_evidence_files()` prefers `full_val/<task>/evidence.json` over `evidence/*.json`.
  - Proof: `tests/test_pipeline_llm.py`, `tests/test_gates_report.py`, `tests/test_tui.py`, `tests/test_cli.py` (all pass inside `80 passed` `pytest -v`).
- **Phase B (Quality Gates — P1): DONE**
  - **G1 Failure Classification** (`harness/runner.py`): Classifies `nop` failures (`assertion_error`, `missing_attribute_or_option`), accepts collected per-test `cannot import name ... from 'click...'` / `JSONDecodeError` (`errors == 0`), and rejects collection errors, `SyntaxError`, `ModuleNotFoundError`, and fixture errors.
  - **G3 AST Mutation Upgrade** (`gates/mutation.py`): 7 diff-scoped AST operators (`cmp_flip`, `bool_negate`, `bool_op_swap`, `return_none`, `const_delta`, `stmt_delete`, `arg_drop`) with invalid/equivalent filtering and surviving-mutant reporting (`file`, `line`, `operator`) in `evidence.json` and `REPORT.md`.
  - **G7 Behavioral Novelty** (`propose/guards.py`): Runs `fail_to_pass` tests inside Docker against `origin/main` and release tag `8.5.1` to reject features that already pass upstream.
  - **G8b Solvability & G8c Alternative Solution** (`gates/solvability.py`): K-attempt spec-only solver pass rate (`--with-solvability --solvability-k K --strict-solvability`), alternative implementation check (`--with-alt-solution`), and AST context slicing + `FileEdit` key-alias coercion.
- **Phase C (`runs/submission_5/` Clean Run — PARTIAL / HONEST GATE REPORT)**
  - `runs/final_5/` was left **100% untouched**.
  - With 2-key rotation active in `.env`, `factory run --resume` completed cleanly with **zero `503` drops** and **5/5 tasks passing Stage 6 (`G1_nop=0.0`, `G2_oracle=1.0`, `G7_behavioral=PASS`)** across all 5 variation buckets with **0 manual edits**.
  - Running the full **strict Phase B gate suite** (`G1–G8c` + `3x` `G5_flakiness` + `7`-operator AST `G3` + real LLM `G4`) yielded: `5/5` pass `G1`, `G2`, `G5` (`3x`), `G6`, and `G7_behavioral`; `2/5` pass `G4` LLM judge (`command-alias-resolution`, `context-parameter-source-chaining`); `2/5` pass strict `>=70%` 7-op AST `G3` (`table-output-formatter` 73%, `default-map-file-loader` 80%; overall AST mutation avg `63%`).
  - `harbor lint`: **0 schema/metadata errors** across all 5 `task.toml` files; all 5 show only the documented `[shared-verifier]` notice.
  - Offline `--replay`: ran deterministically through Stage 3/4/5 and failed at `env-prefix-override` patch-repair `retry 2/2` (`ReplayMiss`, exit `2`) due to volatile `pytest` duration strings inside pre-fix recorded Docker logs (fixed for future runs in `author.py`; documented in `OPEN_QUESTIONS.md`).
- **Phase D (Scorecard, Metadata, Offline Hygiene & Docs): DONE**
  - One-page scorecard in `report/evidence.py` (`REPORT.md`), `difficulty`/`category`/`tags` metadata in `harbor/package.py`, static `G6_hygiene` network API ban (`gates/hygiene.py`), `scripts/demo.sh` offline replay helper, secret-history scan (`NO_SECRETS_IN_GIT_HISTORY`), fresh-clone install + `pytest` pass (`79/79` at check time; `80/80` after timing-normalization commit), and updated `README.md`, `TECH_DOC.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md`, `MANUAL_INTERVENTIONS.md`, `.workflows/ANCHOR.md`.
  - Second-repo generality stretch (`Item 17`): skipped per deadline priority after full validation.

## 2. Final Scorecard (`runs/submission_5/`)

Funnel: `20` initial candidates proposed (`4` rejected by `G8_variation` in Stage 4; `+2` refill rounds for `validation_semantics`), `17` candidate packages authored/evaluated across fallbacks, **5 distinct bucket tasks completed Stage 6 (`0` manual edits)**.

| Task | Bucket | G1 nop | G2 oracle | G3 AST Mut | G4 Judge | G5 3x | G6 Hygiene | G7 Behavioral | G8b Solvability | G8c Alt Solution |
|---|---|---|---|---|---|---|---|---|---|---|
| `command-alias-resolution` | `new_rule` | `0.0` PASS | `1.0` PASS | `10/15` (`67%`) FAIL | **PASS** | `3x` PASS | PASS | PASS (`0/6`) | `0/2` (`unsolvable`) WARN | WARN (`over-spec`) |
| `context-parameter-source-chaining` | `feature_interaction` | `0.0` PASS | `1.0` PASS | `9/15` (`60%`) FAIL | **PASS** | `3x` PASS | PASS | PASS (`0/6`) | `2/2` (`100%` balanced) | WARN (`patch/gen`) |
| `table-output-formatter` | `output_formatting` | `0.0` PASS | `1.0` PASS | **`11/15` (`73%`) PASS** | FAIL (R4 `hasattr` check) | `3x` PASS | PASS | PASS (`0/6`) | `2/2` (`100%` balanced) | **PASS** (`154` lines) |
| `file-permission-mode-validation` | `validation_semantics` | `0.0` PASS | `1.0` PASS | `5/15` (`33%`) FAIL | FAIL (R2 `__init__` untested) | `3x` PASS | PASS | PASS (`0/6`) | `2/2` (`100%` balanced) | **PASS** (`76` lines) |
| `default-map-file-loader` | `config_defaults` | `0.0` PASS | `1.0` PASS | **`12/15` (`80%`) PASS** | FAIL (R2/R3 edge cases) | `3x` PASS | PASS | PASS (`0/6`) | `1/2` (`50%` balanced) | WARN (`patch/gen`) |

## 3. Manual Interventions & Handled Gate Failures

- **Manual edits to generated tasks:** **None (`0`)** — documented in `MANUAL_INTERVENTIONS.md`.
- **Pipeline / gate fixes discovered and fixed cleanly in code (zero task edits):**
  1. Earlier single-key `503` failures disappeared after activating 2-key rotation in `.env` (`unique_keys: 2`).
  2. `G1_nop` false rejections on per-test `ImportError: cannot import name '...' from 'click...'` and `json.decoder.JSONDecodeError` fixed in `harness/runner.py` when `errors == 0`.
  3. `author.py` abstract `click.Parameter` / default `--help` prompt hints + failure-excerpt dot stripping (`_extract_failure_excerpt`), plus uncovered-bucket refill rounds in `cli.py` and `proposer.py` completed `5/5` Stage 6 tasks cleanly.
  4. `G6_hygiene` false flags on documented function signatures (`def load_default_map_from_file(`) and docstrings fixed in `gates/hygiene.py`.
  5. `FileEdit` key-alias coercion (`file` -> `path`, `new_text` -> `replace`) fixed `G8c_alt_solution` schema execution in Docker.

## 4. Models & Self-Grading Status

- `propose`: `gemini-flash-lite-latest`
- `author`: `gemini-flash-lite-latest`
- `judge` (G4): `gemini-flash-lite-latest` — **self-grading warning emitted** (`judge_independent_of_author=false`; both `gemini` family because only Google AI Studio keys were active in `.env`). `--strict-judge` fail-closed path verified by unit test in `tests/test_cli.py`.
- `solver` (G8b / G8c): `gemini-flash-lite-latest` — **self-solving warning emitted** (`solver_independent_of_author=false`).

## 5. Replay & Fresh-Clone Results

- **Fresh-clone test (`/tmp/tf_fresh_clone`):** `git clone .`, fresh `python3 -m venv`, `pip install -r requirements.lock`, `pip install --no-deps -e .`, `factory --help`, and `pytest -q` -> **79 passed in 5.18s** (`0` failures; run prior to adding the final `test_extract_failure_excerpt_normalizes_timings_and_dirs` test which brought the main suite to `80 passed`).
- **Offline `--replay` (`runs/submission_5/llm_cache/`):** Replayed Stage 3/4/5 and Stage 6 retry 1 deterministically with zero API calls (`--no-fetch`), aborted with `ReplayMiss` (exit `2`) at `env-prefix-override` `retry 2/2` because the recorded Docker `pytest` output embedded a runtime duration (`in X.XXs`) that varied between Docker invocations. `_extract_failure_excerpt` now normalizes volatile `in \d+\.\d+s` and `pytest-of-*` strings for future runs.

## 6. Checks, Tests, and Commit History

- `.venv/bin/ruff check src tests`: `All checks passed!`
- `.venv/bin/mypy src`: `Success: no issues found in 28 source files`
- `.venv/bin/pytest -v`: **80 passed** (verified after final code edit; re-run cleanly after final docs commit)
- `git log -p` secret scan: `NO_SECRETS_IN_GIT_HISTORY`; `.env`, `runs/`, `repos/`, `.agents/` confirmed gitignored.

## 7. Remaining Risks & What I Need From You

1. **Cross-family `JUDGE_MODEL` / `SOLVER_MODEL`:** Setting `JUDGE_MODEL` (and `JUDGE_API_KEY` / `JUDGE_BASE_URL`) + `SOLVER_MODEL` from a non-Gemini model family removes the same-family G4/G8b warning (`--strict-judge` will pass instead of failing closed).
2. **Strict G4 / AST-G3 thresholds under `gemini-flash-lite-latest`:** Without manual edits, `gemini-flash-lite-latest` cleared `G1+G2+G5+G6+G7` `5/5`, `G4` `2/5`, and strict 7-op AST `G3` `2/5`. If you want `5/5` on G4 & G3 as well, re-authoring with a stronger `AUTHOR_MODEL` or targeted prompt/patch retries can close the remaining 3 G4/G3 gaps automatically.
3. **Demo video & TUI screenshots:** Interactive TUI inspection (`./.venv/bin/factory tui --out runs/submission_5`) and video recording are ready whenever you capture screenshots for slides.
