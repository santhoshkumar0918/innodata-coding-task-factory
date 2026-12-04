# Technical Documentation: Innodata Coding Task Factory (Track 1)

Submission-facing summary of how the factory works, what it assumes, which tools and models it uses, and where it is weaker than it looks. Architecture diagrams are in [ARCHITECTURE.md](ARCHITECTURE.md); setup and run commands are in [README.md](README.md); the decision log is in [DECISIONS.md](DECISIONS.md) and open risks in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

## 1. Overview and goal

The factory (`factory`) is an automated, fail-closed Python `3.12+` pipeline. It reads a local clone of `pallets/click` pinned at tag `8.5.1` (peeled commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, BSD-3-Clause) and produces up to `--n` (default 5) distinct new-feature task packages in Harbor `0.25.x` format:

```text
<task>/
├── instruction.md        # only file the evaluated agent sees
├── task.toml             # schema_version "1.4", [metadata].base_commit
├── environment/Dockerfile
├── solution/solve.sh     # reference patch applied with git apply
└── tests/                # test.sh, test_feature.py, fail_to_pass.json, pass_to_pass.json
```

Every stage writes JSON to the run directory (`--out`), so runs can be inspected and resumed with `--resume`. Rejected candidates are written with the gate and reason.

## 2. Pipeline stages and design decisions

1. **Stage 1, Profile (`profile/profiler.py`).** Runs the click test suite 3 times at `base_commit`, quarantines flaky tests, and writes the tests that pass every time to `pass_to_pass.json` (`2434` stable tests at `8.5.1`). Aborts if the baseline is not green. *Why:* tasks must start from a commit where all existing tests pass, and flaky tests would make `nop`/`oracle` non-deterministic.
2. **Stage 2, Map (`map/mapper.py`).** Parses `src/click` with `ast` into an inventory of public modules, classes, functions and extension seams (`17` modules, `367` symbols). *Why:* grounds proposals in real code instead of invented APIs.
3. **Stage 3, Propose (`propose/proposer.py`).** The LLM proposes candidate features, each tagged with one variation bucket and the new public symbols it adds. Output is pydantic-validated, so proposals are machine-checkable.
4. **Stage 4, Guards (`propose/guards.py`).** G7 novelty and G8 variation (section 4). Every rejection is logged.
5. **Stage 5, Spec-first authoring (`author/author.py`).**
   - **5a `instruction.md`:** self-contained spec with numbered requirements and no solution or test leakage.
   - **5b `test_feature.py`:** standalone `pytest` tests written **from `instruction.md` only**, before the patch exists, so tests follow the spec rather than one implementation.
   - **5c `solution/solve.sh`:** the model returns structured `search`/`replace` edits, applied in an isolated `git worktree` with an AST syntax check and an indentation-tolerant unique-line fallback; the result is exported as a `git diff` into `solve.sh`. Context is AST-targeted with per-file budgets because `src/click/core.py` is ~149 KB.
6. **Stage 6, Validation (`harness/runner.py`, `gates/`).** Gates G1–G6 (section 3). If `oracle` does not reach `1.0`, the verifier log is fed back to the model for up to 2 patch-repair retries. A gate that cannot run rejects the task.
7. **Stage 7, Package and report (`harbor/`, `report/`).** Writes the packages, per-task `evidence/*.json`, `run_summary.json`, and `factory report` Markdown.

**Reward** (`harbor/reward.py`, rendered into `tests/test.sh`): any `pass_to_pass` failure → `0.0`; all `fail_to_pass` pass → `1.0`; otherwise the fraction of feature tests that pass (so `0.0` under `nop`). G1 reads the verifier logs to confirm `nop`'s `0.0` comes from failing feature tests with regressions passing, not from a broken environment.

## 3. Validation gates

| Gate | Check | Implementation |
|---|---|---|
| G0 Baseline | Full suite green 3/3 at `base_commit` | Stage 1 |
| G1 Nop | `harbor run -a nop` → `0.0`, feature tests fail on assertions/missing attrs, regressions pass | `harness/runner.py` (`classify_nop_failure_reasons` rejects `ImportError`/`SyntaxError`/fixture errors) |
| G2 Oracle | `harbor run -a oracle` → `1.0` | `harness/runner.py` |
| G3 Mutation | Feature tests kill ≥ 70% of diff-scoped AST mutants | `gates/mutation.py`: AST mutator over diff-changed lines (`cmp_flip`, `bool_negate`, `bool_op_swap`, `return_none`, `const_delta`, `stmt_delete`, `arg_drop`), filtering invalid/equivalent mutants and reporting surviving mutants |
| G4 Spec alignment | `instruction.md` requirements ↔ tests | `gates/alignment.py` + `cli.py`: structural + LLM judge (`g4-align-v2`); warns on same family as author and fails closed under `--strict-judge` |
| G5 Flakiness | `nop` and `oracle` repeated 3×, identical results | `gates/flakiness.py` |
| G6 Hygiene | Required files, 40-char SHA, clean Dockerfile, no leakage, no network APIs | `gates/hygiene.py` (blocks `urllib.request`, `requests`, `httpx`, `aiohttp`, `http.client`, `socket` in feature tests) |
| G7 Novelty | Name-based corpus + behavioral upstream run | `propose/guards.py`: checks upstream code/docs/commits AND executes `fail_to_pass` in Docker against `origin/main` and latest release tag |
| G8 Variation | 5 non-overlapping buckets, distinct symbols, low similarity | `propose/guards.py` |
| G8b Solvability | Independent solver K-attempt pass rate from `instruction.md` only | `gates/solvability.py`: records `0/K` (`unsolvable`) and tiny-diff `K/K` (`trivial`); `--strict-solvability` fails on flagged tasks |
| G8c Alt solution | Second structurally different implementation from spec only | `gates/solvability.py`: detects over-specified tests when alternative design fails hidden tests |

## 4. Variation and novelty strategy

**Variation (G8).** Each proposal is tagged with one of five buckets, and at most one task is accepted per bucket:

1. `new_rule`: new option/parameter rule
2. `feature_interaction`: interaction between groups, contexts, callbacks
3. `output_formatting`: help/usage/output formatting
4. `validation_semantics`: validation or error semantics
5. `config_defaults`: configuration, defaults, envvars

Proposals are also rejected if they share a new symbol with an accepted task, or if their title + summary + requirements have token Jaccard similarity ≥ `0.55` with an accepted task.

**Novelty (G7).** Before proposing, `factory run` fetches `--upstream-ref` (default `origin/main`; `--no-fetch` uses the local ref) and reads, from git objects, click's `src/` plus `docs/`, `CHANGES.*` and `README.*` at both `base_commit` and the upstream tip, and the full messages of every commit in `base_commit..upstream`. A proposal is rejected if any declared new symbol (the dotted name and its leaf, e.g. `Group.aliases` → `aliases`) appears with word boundaries in that code; prose and commit messages are checked only for identifier-like terms (flags, or names with `_`, `.` or capitals) to avoid rejecting ordinary English words. If the clone, base commit or upstream ref cannot be read, the run exits with status 1 rather than skipping the check. Corpus metadata (upstream SHA, commits ahead, paths) is saved to `novelty_corpus.json`. Proposals whose title or summary uses bug-fix language are rejected.

**Reproducibility.** Every LLM response is recorded in `<out>/llm_cache/`, keyed by a SHA-256 of model, temperature, seed and prompts. `factory run --replay <cache>` serves every call from the cache with no API key and exits with status 2 on any cache miss.

## 5. Declared tools, models and environment

| Item | Value |
|---|---|
| Target repo | `pallets/click` `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), BSD-3-Clause |
| Python | 3.12+ (`harbor==0.25.0` requires `>=3.12`); tested on `3.12.13`, `3.13.12`, container `3.13`. Dependencies pinned in `requirements.lock`. |
| Harness | `harbor==0.25.0`; Docker `29.9.0` on `linux/x86_64` (reference runner; Arch/Omarchy also needs `docker-compose` and `docker-buildx`); Colima `29.5.2` on macOS `arm64` with `--platform linux/amd64` verified |
| Other | `pytest==9.2.0`, `openai`, `pydantic`, `python-dotenv`, Python `ast`, `git apply` |
| LLM access | Role-based client (`PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`) with `OPENAI_*`/`MODEL_NAME` defaults, `FALLBACK_*` provider failover, key rotation, capped backoff (`max(6, keys*3)`), and `LLM_TIMEOUT_SEC` (default `120s`). |
| Model, reference run | `gemini-flash-lite-latest` via Google AI Studio's OpenAI-compatible endpoint (free tier), `linux/x86_64` |
| Model, evaluation run | `nvidia/nemotron-3.5-super-vl-120b-a12b` via NVIDIA NIM (`https://integrate.api.nvidia.com/v1`), macOS `arm64` |
| Generation settings | temperature `0.2`, seed from `--seed` (default `42`, not sent to Google's endpoint), JSON-object response mode, pydantic-validated outputs |
| Prompt versions | `author-v1:{spec,tests,patch,patch_fix}`, `g4-align-v2`; logged with model name for every call in `run_summary.json` |

## 6. Validation results and manual fixes

### A. Linux `x86_64` reference run (`gemini-flash-lite-latest`, `runs/final_5/`)

Generated output is gitignored and not committed to this repo. From 15 proposals, 4 were rejected by G8 and 5 tasks were accepted, one per bucket. All 5 passed `factory validate --with-mutation --with-flakiness`:

| Task | Bucket | nop | oracle | G3 mutation | G4 | G5 | G6 |
|---|---|---|---|---|---|---|---|
| `add-strict-option-conflict-rule` | `new_rule` | 0.0 | 1.0 (6/6) | 13/15 (0.87) | Pass* | 3× Pass | Clean |
| `context-scoped-theme-defaults` | `config_defaults` | 0.0 | 1.0 (6/6) | 8/10 (0.80) | Pass* | 3× Pass | Clean |
| `group-command-alias-interaction` | `feature_interaction` | 0.0 | 1.0 (7/7) | 12/15 (0.80) | Pass* | 3× Pass | Clean |
| `interactive-prompt-type-validation` | `validation_semantics` | 0.0 | 1.0 (7/7) | 3/3 (1.00) | Pass* | 3× Pass | Clean |
| `markdown-help-output-formatter` | `output_formatting` | 0.0 | 1.0 (7/7) | 5/5 (1.00) | Pass* | 3× Pass | Clean |

\* Structural check only: this run predates the LLM judge in `factory validate`. See Known limitations.

**Manual fixes** (detailed in `runs/final_5/EVIDENCE_REPORT.md` section 5 on the reference runner):

- subclass ordering below `HelpFormatter` in `formatting.py`
- `Option.__init__` `conflicts_with` handling
- standalone `CliRunner` / `visible_prompt_func` test fixtures
- `prompt_with_validation` export
- G6 signature line-wrapping

The root causes were then fixed in the pipeline (`author/author.py`, `llm/client.py`, `gates/mutation.py`, `report/evidence.py`, `cli.py`).

### B. NVIDIA NIM evaluation run (macOS `arm64`)

With `nvidia/nemotron-3.5-super-vl-120b-a12b`, partial oracle scores up to `0.8333` (`parameter-validation-pipeline`) were observed, but `0/5` tasks reached `1.0` fully autonomously.

### C. Reproducing

```bash
factory run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 5 --seed 42 --out runs/final_5
factory validate --task runs/final_5/tasks/<task> --out runs/final_5/full_val/<task> --with-mutation --with-flakiness
factory report --out runs/final_5
```

LLM output is not bit-reproducible across providers or model updates, even with a fixed seed, so a regenerated run may produce different tasks.

## 7. Assumptions

- The click suite at `base_commit` is deterministic once flaky tests are quarantined (observed: 3/3 green, 0 flaky).
- Feature tests run offline. Harbor's Docker provider (`0.25.0`) rejects `network_mode = "no-network"`, so packages declare `network_mode = "public"`. Mitigations: all dependencies (`pytest`, `click`) are pre-installed during `docker build`, feature tests make zero network calls, and `G6_hygiene` enforces a static AST/regex ban on network APIs (`requests`, `httpx`, `aiohttp`, `urllib.request`, `http.client`, `socket`) in `tests/test_feature.py`.
- `instruction.md` is the only file the evaluated agent sees; tests and solution are mounted only at verification time.

## Known limitations

- **G4 in the reference run was structural only.** The run in 6A predates the judge being wired into `factory validate`, so its `Pass` means "has numbered requirements and test functions". UNVERIFIED: the 5 tasks have not been re-validated with the judge. The judge is itself an LLM: use a different model family from the author (`JUDGE_MODEL`) to avoid self-grading, and treat its verdict as a check, not proof.
- **G7 behavioral + name checks.** Name-based corpus checks (`src/`, docs, changelog, full commits) run upfront, and `G7_behavioral` executes `fail_to_pass` tests in Docker against `origin/main` and latest release tag to reject already-existing features. Proposals against open unmerged PRs/forks outside `upstream_ref` are still out of scope.
- **G3 mutation.** Uses 7 diff-scoped AST operators and excludes invalid/equivalent mutants; only mutates diff-introduced lines (max 15 per file), not untouched core functions.
- **Container network isolation.** Harbor `0.25.0` rejects `network_mode = "no-network"`; offline execution relies on pre-installed image deps plus `G6_hygiene`'s static ban on network imports/calls rather than iptables blocking.
- **Patch authoring depends on the model.** Producing exact `search`/`replace` blocks across multi-file edits in a 149 KB `core.py` is the main failure point; weaker models (see 6B) fail here.
- **One repository only.** Profile, map and Dockerfile rendering assume a pure-Python `src/` layout.
