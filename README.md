# Innodata Coding Task Factory (Track 1)

An automated **Coding Task Factory** that reads a pinned, unmodified open-source repository (`pallets/click`, release `8.5.1`) and generates **5 distinct, substantively different new-feature task packages** in **Harbor 0.25.x** format — each validated inside Docker with `nop` (`0.0` + failure-reason classification), `oracle` (`1.0`), repeatability reruns, diff-scoped AST mutation testing, upstream behavioral novelty, K-attempt solvability, and alternative-solution checks.

> For deep technical architecture and internal pipeline diagrams, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Why This Matters

AI coding benchmarks often fail because tasks are hand-written, leak git history, test bug fixes instead of new features, or have weak tests that pass broken code.  
This factory solves that automatically with a **spec-first, fail-closed pipeline**:

- **New features only** — zero bug-fix tasks; every task starts from the unmodified `pallets/click` commit (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
- **Novelty check (fail closed)** — name-based corpus scan across upstream code, docs, changelog, and commit history PLUS **G7 behavioral novelty** executing `fail_to_pass` tests inside Docker against `origin/main` and latest release tag to reject features that already pass upstream.
- **LLM spec/test judge (`G4`) & independent gates (`G8b`/`G8c`)** — `factory validate` runs a judge (`JUDGE_*`, warns on same family as author; `--strict-judge` fails closed), optional K-attempt independent solvability (`--with-solvability --solvability-k 3`, `--strict-solvability`), and alternative-solution check (`--with-alt-solution`) to surface over-specified tests.
- **Reproducible without keys (1-command demo)** — every run records responses in `llm_cache/`; `./scripts/demo.sh` or `factory run --replay` reproduces the run offline with no API key.
- **5 distinct tasks** — forced across 5 different change categories (`new_rule`, `feature_interaction`, `output_formatting`, `validation_semantics`, `config_defaults`).
- **Real Docker validation** — every task must pass Harbor `nop` (`0.0` with missing-feature errors, rejecting `ImportError`/`SyntaxError`/fixture errors) and `oracle` (`1.0`), repeated 3x (`G5`), offline hygiene (`G6`, including static ban on network calls), and diff-scoped AST mutation testing (`G3`, threshold `0.70`).
- **Resilient multi-provider LLM layer** — role-based models (`PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`), multi-key rotation, capped backoff on 503/429/timeout, and optional `FALLBACK_*` provider failover.

---

## User & Judge Flow

```mermaid
flowchart LR
    A["1. Clone & Setup\n(.venv + Docker)"] --> B["2. Run Factory\n(factory run --repo ... --n 5)"]
    B --> C["3. Automated Generation\n(Profile -> Map -> Propose -> Author)"]
    C --> D["4. Fail-Closed Gates\n(nop=0.0, oracle=1.0, mutation, 3x flake)"]
    D --> E["5. Inspect Output\n(5 Harbor Packages + Evidence JSON)"]
    E --> F["6. Verify with Harbor\n(harbor run -a nop / -a oracle)"]
```

---

## Quick Start

### Prerequisites
- Python **3.12+** (`harbor==0.25.0` requires `>=3.12`)
- **Git**
- **Docker** (running daemon; `linux/amd64` tested for final submission)

### 1. Install
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.lock   # pinned, cross-platform lockfile (uv pip compile --universal)
pip install --no-deps -e .
```

Verify Harbor and factory CLI:
```bash
harbor --version
factory --help
pytest
```

### 2. Configure Model Access (Environment Variables Only)
The factory uses an OpenAI-compatible interface (supports local Ollama or hosted APIs):
```bash
export OPENAI_BASE_URL="http://localhost:11434/v1"   # or event-provided endpoint
export OPENAI_API_KEY="ollama"                       # or event-provided key
export MODEL_NAME="qwen2.5-coder:14b"
```

### 3. Run the Factory
Clone click with its normal `origin` remote. The novelty check fetches `origin/main` from it on every run.
```bash
git clone https://github.com/pallets/click repos/click
factory run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 5 --seed 42 --out runs/latest
```

### 4. Validate Any Generated Task Package with Harbor
```bash
harbor run -p <task_dir> -a nop -k 1 -o runs/val_nop --no-delete -y      # Expected: 0.0 (feature tests fail, regressions pass)
harbor run -p <task_dir> -a oracle -k 1 -o runs/val_oracle --no-delete -y # Expected: 1.0 (all feature + regression tests pass)
```
Or run all quality gates (`G1`–`G8c`) at once:
```bash
factory validate --task <task_dir> --out runs/val/<task> \
  --with-mutation --with-flakiness --with-solvability --with-alt-solution
```

### 5. Reproduce Offline in One Command (Record / Replay)
Every `factory run` records each model response in `<out>/llm_cache/` (prompts and responses only; no keys or endpoints). Replaying that cache regenerates the exact tasks with no API key:
```bash
./scripts/demo.sh runs/submission_5/llm_cache runs/demo_replay
```
Or directly via CLI:
```bash
factory run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 5 --out runs/replay \
  --replay runs/submission_5/llm_cache
```
Replay uses the model name and seed recorded in the cache's `manifest.json`. If the run asks for anything not in the cache (different commit, code version or prompts), it stops with exit code `2` instead of calling a model. Profiling and Harbor/Docker validation still run for real. Use `--llm-cache <dir>` to record elsewhere, or `--no-llm-cache` to disable recording.

### 6. What Each Command Needs (Network and Keys)
Checks that can't run make the command **fail**, not pass silently. Use this table to choose what to provide, or which flag to use instead:

| Command | Internet | Model endpoint | Fails with no access | Opt-out |
|---|---|---|---|---|
| `harbor run -a nop` / `-a oracle` | Yes: the task's Docker image fetches click from GitHub and installs from PyPI on first build | No | Docker build error | none |
| `factory validate` | Yes: same Docker build | Yes, for the G4 judge: `JUDGE_*`, otherwise `OPENAI_*` / `MODEL_NAME`, otherwise local Ollama at `localhost:11434` | G4 fails for every task (`fail_closed: LLM judge did not return a verdict`) | `--skip-llm-judge` (G4 = structural check only, recorded as `llm_judged: false`) |
| `factory run` | Yes: Docker, plus `git fetch origin main` for the novelty check | Yes (`OPENAI_*`, `MODEL_NAME`, or local Ollama) | No upstream: exit `1` ("Novelty check unavailable"), before any model call | `--no-fetch` uses the local `origin/main`, which must already exist in the clone |
| `factory run --replay <cache>` | Yes: Docker and the novelty fetch | **No** | exit `2` on a cache miss | `--no-fetch` as above |

Notes:
- `--no-fetch` doesn't skip novelty. It checks against whatever `origin/main` the clone already has. A clone that doesn't link back to GitHub (no `origin/main`, e.g. a tarball or `git clone --single-branch` of a tag) can't use it, so clone as in step 3.
- On replay, upstream may have moved since the run was recorded. If a newly merged upstream feature now matches a proposal, that proposal is rejected. To compare against the same upstream as the recording, check `upstream_sha` in the recorded run's `novelty_corpus.json`, then run with `--no-fetch` against a clone whose `origin/main` is at that SHA.
- With no key at all, judges can still check the packages with the two `harbor run` commands in step 4 (Docker and internet only).

### 7. Inspect or Live-Watch Runs with the Rich TUI
Shows the run's headline numbers (tasks valid, buckets covered, average mutation score, rejected candidates), the pipeline funnel, a per-task gate scorecard with the reason for any failure, and an inspector for each task's `instruction.md`, reference patch, gates and feature tests, plus rejected candidates and the live log. It is read-only and works offline on Linux, macOS and Windows:
```bash
factory tui --out runs/latest                # Interactive live watcher (press ? for keys)
factory tui --out runs/latest --once         # Non-interactive single snapshot
factory run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 5 --out runs/latest --tui
```

| Keys | Action |
|---|---|
| `↑`/`↓`, `j`/`k` | Select task |
| `Tab`, `←`/`→`, `1`–`5` | Switch view: Spec, Diff, Gates & Tests, Guards, Log |
| `PgUp`/`PgDn`, `Space`/`b`, `J`/`K`, `Home`/`End` | Scroll the current view |
| `?` | Help: keys and what each gate proves |
| `r` / `q` | Reload / quit |

---

## Generated Task Package Structure (Harbor `0.25.x`)

Each generated task is a self-contained folder:
```text
<task-name>/
├── instruction.md          # ONLY file visible to the evaluated AI agent
├── task.toml               # schema_version = "1.4", base_commit, verifier/environment config
├── environment/Dockerfile  # Pinned Python + bash + click at base_commit (no tests/, no solution/)
├── solution/solve.sh       # Reference patch applied via git apply
└── tests/
    ├── test.sh             # Deterministic pytest runner -> /logs/verifier/reward.txt
    ├── fail_to_pass.json   # New feature tests
    └── pass_to_pass.json   # Existing regression tests
```

---

## Declared Tools & Repository Layout

- **Target Repository:** `pallets/click` (`BSD-3-Clause`, pinned at tag `8.5.1` / `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
- **Tooling:** Python `3.12+` (tested on `3.12.13` and container `3.13`), `harbor==0.25.0`, Docker (`29.9.0` on `linux/x86_64`), `pytest==9.2.0`, Python `ast`
- **Declared LLM Model (Phase 5 F-Run):** `gemini-flash-lite-latest` via Google AI Studio OpenAI-compatible free tier (`https://generativelanguage.googleapis.com/v1beta/openai/`)
- **Repository Layout:**
  - `src/task_factory/` — factory CLI and pipeline modules
  - `tests/` — factory unit & integration tests (`28/28` passing)
  - `.agents/skills/` — workspace skills (`11` skills)
  - `.workflows/` — agentic workflow routing (`AGENTS.md`), live state (`ANCHOR.md`), subagents, and skills
  - `ARCHITECTURE.md` — full technical architecture and Mermaid diagrams
  - `TECH_DOC.md` — submission technical document (design, gates, models, variation strategy, results, known limitations)
  - `DECISIONS.md` & `OPEN_QUESTIONS.md` — engineering decision log and open risks
  - `requirements.lock` — pinned dependency lockfile

---

## Phase 5 & Phase 6 Validation Summary (`runs/final_5/`, `linux/x86_64`)

Baseline: `2434` stable passing tests (3/3 runs, `0` flaky) and `17` modules / `367` symbols mapped via AST. From `15` proposed candidates (`4` rejected by `G8_variation`), all **5 distinct tasks** were authored across all 5 buckets and passed full Harbor CLI validation (`factory validate --with-mutation --with-flakiness`: `G1_nop`, `G2_oracle`, `G3_mutation`, `G4_spec_alignment` (structural check only, see below), `G5_flakiness` 3x, `G6_hygiene`) on `linux/x86_64`:

| Task | Bucket | `G1 nop` | `G2 oracle` | `G3` Mutation | `G4` | `G5` 3x | `G6` |
|---|---|---|---|---|---|---|---|
| `add-strict-option-conflict-rule` | `new_rule` | `0.0` (P2P pass) | `1.0` (6/6) | `13/15` (`0.8667`) | Pass | Pass | Clean |
| `context-scoped-theme-defaults` | `config_defaults` | `0.0` (P2P pass) | `1.0` (6/6) | `8/10` (`0.8000`) | Pass | Pass | Clean |
| `group-command-alias-interaction` | `feature_interaction` | `0.0` (P2P pass) | `1.0` (7/7) | `12/15` (`0.8000`) | Pass | Pass | Clean |
| `interactive-prompt-type-validation` | `validation_semantics` | `0.0` (P2P pass) | `1.0` (7/7) | `3/3` (`1.0000`) | Pass | Pass | Clean |
| `markdown-help-output-formatter` | `output_formatting` | `0.0` (P2P pass) | `1.0` (7/7) | `5/5` (`1.0000`) | Pass | Pass | Clean |

- **Manual Fixes Applied & Documented:** See `runs/final_5/EVIDENCE_REPORT.md` Section 5 (fixed subclass ordering below `HelpFormatter` in `formatting.py`, `Option.__init__` `conflicts_with` handling, standalone `CliRunner` / `visible_prompt_func` test fixtures, `prompt_with_validation` export, and `G6` signature line-wrapping). Pipeline root causes were also fixed in `src/task_factory/author/author.py`, `src/task_factory/llm/client.py`, `src/task_factory/gates/mutation.py`, `src/task_factory/report/evidence.py`, and `src/task_factory/cli.py`.
- **G4 note:** these results predate the LLM judge being wired into `factory validate`, so the `Pass` above means every task has numbered requirements and `test_*` functions. Re-running `factory validate` now also runs the judge (set `JUDGE_MODEL` etc. to a different model family than the author). UNVERIFIED: the 5 tasks have not yet been re-validated with the judge.
- **Harbor Compose Note:** Running `harbor run` / `factory validate` on Arch/Omarchy requires `docker-compose` and `docker-buildx` alongside `docker`.
