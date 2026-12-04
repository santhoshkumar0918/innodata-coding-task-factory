# Technical Document: Innodata Coding Task Factory (Track 1)

Submission-facing summary of how the factory works, what it assumes, which tools and models it uses, and where it is weaker than it looks. Architecture diagrams are in [ARCHITECTURE.md](ARCHITECTURE.md); setup and run commands are in [README.md](README.md).

## 1. What it produces

`factory run` reads a local clone of `pallets/click` pinned at tag `8.5.1` (peeled commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, BSD-3-Clause) and writes up to `--n` new-feature task packages in Harbor `0.25.x` format:

```text
<task>/
├── instruction.md        # only file the evaluated agent sees
├── task.toml             # schema_version "1.4", [metadata].base_commit
├── environment/Dockerfile
├── solution/solve.sh     # reference patch applied with git apply
└── tests/                # test.sh, test_feature.py, fail_to_pass.json, pass_to_pass.json
```

Every stage writes JSON to the run directory (`--out`), so runs can be inspected and resumed with `--resume`. Rejected candidates are written with the gate and reason.

## 2. Pipeline and design decisions

| Stage | Module | What it does | Why |
|---|---|---|---|
| 1 Profile | `profile/profiler.py` | Runs the click test suite 3 times at `base_commit`; keeps only tests that pass every time as `pass_to_pass`; aborts if the baseline is not green. | Tasks must start from a commit where all existing tests pass; flaky tests would make `nop`/`oracle` non-deterministic. |
| 2 Map | `map/mapper.py` | Parses click's source with `ast` into an inventory of modules and public symbols (17 modules / 367 symbols at `8.5.1`). | Grounds proposals in real extension points instead of hallucinated APIs. |
| 3 Propose | `propose/proposer.py` | LLM proposes candidate features, each tagged with one of 5 variation buckets and its new public symbols. | Structured output (pydantic) makes proposals machine-checkable. |
| 4 Guard | `propose/guards.py` | G7 novelty and G8 variation (see section 4). | Enforces "features only", "not upstream", and "5 distinct tasks". |
| 5 Author | `author/author.py` | Spec first: writes `instruction.md` with numbered requirements, then feature tests **from the spec only**, then the reference patch in an isolated worktree. Patch failures and oracle failures are fed back to the model for retry. | Writing tests before the patch keeps tests tied to the spec rather than to one implementation. |
| 6 Gates | `gates/`, `harness/runner.py` | G1–G6 (section 3). Any gate that cannot run rejects the task. | Fail closed. |
| 7 Report | `harbor/package.py`, `report/evidence.py` | Writes packages, per-task evidence JSON, `run_summary.json`; `factory report` renders Markdown. | Evidence for judges. |

Reward (`harbor/reward.py`, rendered into `tests/test.sh`): any `pass_to_pass` failure → `0.0`; all `fail_to_pass` pass → `1.0`; otherwise the fraction of feature tests that pass (so `0.0` under `nop`). G1 checks the logs to confirm that `nop`'s `0.0` comes from failing feature tests with regressions passing, not from a broken environment.

## 3. Validation gates

| Gate | Check | Implementation |
|---|---|---|
| G0 Baseline | Full suite green 3/3 at `base_commit` | Stage 1 |
| G1 Nop | `harbor run -a nop` → `0.0`, feature tests fail, regressions pass | `harness/runner.py` |
| G2 Oracle | `harbor run -a oracle` → `1.0` | `harness/runner.py` |
| G3 Mutation | Feature tests kill ≥ 70% of mutants | `gates/mutation.py`: built-in diff-scoped mutator. Swaps `==`/`!=`, `is None`/`is not None`, `in`/`not in`, `True`/`False` on lines **added by the reference patch** (max 15 per file), then runs the feature tests in the task's Docker image. Not `mutmut`. |
| G4 Spec alignment | `instruction.md` has numbered requirements; `test_feature.py` has `test_*` functions | `gates/alignment.py`. Optional LLM judge (prompt `g4-align-v1`) runs only when a backend is supplied. |
| G5 Flakiness | `nop` and `oracle` repeated 3×, identical results | `gates/flakiness.py` |
| G6 Hygiene | No solution/test leakage in `instruction.md`; Dockerfile does not copy `tests/` or `solution/`; git history after `base_commit` stripped | `gates/hygiene.py` |
| G7 Novelty | Section 4 | `propose/guards.py` |
| G8 Variation | Section 4 | `propose/guards.py` |

## 4. Variation and novelty strategy

**Variation (G8).** Each proposal is tagged with one of five buckets, and at most one task is accepted per bucket:

1. `new_rule`: new option/parameter rule
2. `feature_interaction`: interaction between groups, contexts, callbacks
3. `output_formatting`: help/usage/output formatting
4. `validation_semantics`: validation or error semantics
5. `config_defaults`: configuration, defaults, envvars

Proposals are also rejected if they share a new symbol with an accepted task, or if their title + summary + requirements have token Jaccard similarity ≥ `0.55` with an accepted task.

**Novelty (G7).** A proposal is rejected if any of its declared new symbols appears (word-boundary match) in click's `src/` or `CHANGES.md` at `base_commit`, or in `git log <base_commit>..origin/main --oneline` when `origin/main` exists in the clone. Proposals whose title or summary uses bug-fix language are rejected.

## 5. Models and tools

| Item | Value |
|---|---|
| LLM access | One OpenAI-compatible client (`llm/client.py`, `openai` SDK). Configured only by env vars: `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `MODEL_NAME` (`GEMINI_*` fallbacks; `OPENAI_API_KEYS` for 429 key rotation). Works with local Ollama (`num_ctx` passed explicitly, default `65536` via `OLLAMA_NUM_CTX`). |
| Model used for the recorded run | `gemini-flash-lite-latest` via Google AI Studio's OpenAI-compatible endpoint (free tier) |
| Code default model | `qwen2.5-coder:14b` (Ollama) when `MODEL_NAME` is unset |
| Generation settings | temperature `0.2`, seed from `--seed` (default `42`), JSON-object response mode, pydantic-validated outputs |
| Prompt versions | `author-v1:{spec,tests,patch,patch_fix}`, `g4-align-v1`; logged with model name for every call |
| Target repo | `pallets/click` `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), BSD-3-Clause |
| Harness | `harbor==0.25.0`, Docker (validated on `linux/x86_64`; Arch/Omarchy also needs `docker-compose` and `docker-buildx`) |
| Python | 3.12+ (`harbor==0.25.0` requires `>=3.12`); dependencies pinned in `requirements.lock` |
| Other | `pytest`, Python `ast`, `git apply` |

## 6. Results of the recorded run

From `runs/final_5/` (generated output, gitignored, not committed to this repo). From 15 proposals, 4 were rejected by G8 and 5 tasks were accepted, one per bucket. All 5 passed G1–G6 on `linux/x86_64`:

| Task | Bucket | nop | oracle | G3 mutation |
|---|---|---|---|---|
| `add-strict-option-conflict-rule` | `new_rule` | 0.0 | 1.0 | 13/15 (0.87) |
| `context-scoped-theme-defaults` | `config_defaults` | 0.0 | 1.0 | 8/10 (0.80) |
| `group-command-alias-interaction` | `feature_interaction` | 0.0 | 1.0 | 12/15 (0.80) |
| `interactive-prompt-type-validation` | `validation_semantics` | 0.0 | 1.0 | 3/3 (1.00) |
| `markdown-help-output-formatter` | `output_formatting` | 0.0 | 1.0 | 5/5 (1.00) |

To regenerate and re-validate on a fresh clone:

```bash
factory run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 5 --seed 42 --out runs/final_5
factory validate --task runs/final_5/<task> --out runs/final_5/full_val/<task> --with-mutation --with-flakiness
factory report --out runs/final_5
```

LLM output is not bit-reproducible across providers or model updates, even with a fixed seed, so a regenerated run may produce different tasks.

## 7. Manual fixes

The recorded run needed manual fixes to generated packages, listed in `runs/final_5/EVIDENCE_REPORT.md` section 5:

- subclass ordering below `HelpFormatter` in `formatting.py`
- `Option.__init__` `conflicts_with` handling
- standalone `CliRunner` / `visible_prompt_func` test fixtures
- `prompt_with_validation` export
- G6 signature line-wrapping

The root causes were then fixed in the pipeline (`author/author.py`, `llm/client.py`, `gates/mutation.py`, `report/evidence.py`, `cli.py`).

## 8. Assumptions

- The click suite at `base_commit` is deterministic once flaky tests are quarantined (observed: 3/3 green, 0 flaky).
- Feature tests run offline. Harbor's Docker provider rejects `network_mode = "no-network"`, so packages declare `network_mode = "public"`. No test makes network calls, but the container is not network-isolated.
- `instruction.md` is the only file the evaluated agent sees; tests and solution are mounted only at verification time.

## Known limitations

- **G4 is structural in the recorded run.** `factory validate` calls the alignment gate without a model backend, so the `Pass` for all 5 tasks means "has numbered requirements and test functions", not "an LLM judge confirmed every assertion is derivable from the spec". Wiring the judge in (ideally a different model family from the author) is the obvious next step.
- **G7 novelty is name-based.** It catches reuse of the same symbol names. It does not catch a feature that already exists under a different name, and it reads upstream commit *messages*, not upstream code. If the clone has no `origin/main`, the upstream part is skipped without a warning. The five accepted features should be checked by hand against current upstream click before submission.
- **G3 mutation is narrow.** Only a handful of operator/boolean swaps on added lines are tried; arithmetic, boundary and deleted-statement mutants are never generated, and equivalent mutants are not filtered out. A high score shows the tests catch these specific swaps, not broken implementations in general.
- **Container network is not disabled** (see Assumptions).
- **One repository only.** Profile, map and Dockerfile rendering are written for a pure-Python `src/` layout; other ecosystems are not supported.
