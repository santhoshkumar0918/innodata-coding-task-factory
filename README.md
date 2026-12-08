# Innodata Coding Task Factory (Track 1 — Team `fail2pass`)

An automated, **fail-closed Coding Task Factory** that reads an unmodified open-source repository (`pallets/click`, release `8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces **5 distinct, substantively different new-feature task packages** in **Harbor 0.25.x** format — with **zero manual task edits**.

Every generated task is validated inside isolated Docker containers (`linux/amd64` / `linux/x86_64`) against `nop` (`0.0` with failure-reason classification), `oracle` (`1.0`), `3×` repeatability, offline hygiene, upstream behavioral novelty, and scored diagnostic signals (7-operator AST mutation testing, LLM spec-alignment judging, spec-only solvability, and alternative-solution checks).

---

## Why This Matters

Hand-written coding benchmarks are slow to build, prone to git-history leakage, often test bug fixes rather than new features, and frequently ship with weak test suites. This factory solves those failure modes with a **spec-first, fail-closed pipeline**:

- **New features only** — zero bug-fix tasks; every task starts from the unmodified `pallets/click` commit (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
- **Forced 5-bucket diversity (`G8`)** — 5 tasks are spread across 5 distinct change categories: `new_rule`, `config_defaults`, `feature_interaction`, `validation_semantics`, and `output_formatting`.
- **Two-tier upstream novelty (`G7`)** — static name/corpus scanning across code, docs, changelog, and commits, plus **behavioral novelty** inside Docker executing `fail_to_pass` tests against `origin/main` to reject features that already exist upstream.
- **Hard blocking vs. scored diagnostic gates (`G0`–`G8c`)** — **7 hard blocking gates** reject any failing or unrunnable task (`fail-closed`), while **4 scored diagnostic gates** (7-op AST mutation, LLM spec judge, K-attempt solvability, alternative solution) are recorded transparently in the evidence report.
- **Zero-key offline replay (`--replay`)** — every `factory run` caches prompts and responses in `llm_cache/`; `./scripts/demo.sh` reproduces the entire run offline with no API key.
- **Resilient multi-provider LLM layer** — supports any OpenAI-compatible endpoint or local Ollama, with role-based model routing (`PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`), multi-key rotation, capped backoff, and `FALLBACK_*` failover.

---

## System Architecture

```mermaid
flowchart TD
    Repo["Pinned Repository (pallets/click 8.5.1 @ cf19179e)"] --> S1["1. Profile & Baseline (G0)"]
    S1 -->|"2,434 stable tests (3/3 runs)"| S2["2. AST Codebase Map"]
    S2 -->|"17 modules / 367 symbols"| S3["3. Propose & Deduplicate"]
    S3 -->|"20 candidates across 5 buckets"| S4{"4. Pre-Author Guards"}
    S4 -->|"G7 Corpus & G8 Bucket"| Rej["Rejected Candidates Log"]
    S4 -->|"Selected per bucket"| S5["5. Author & Package (Harbor 0.25.x)"]
    S5 -->|"instruction.md + patch + tests + Dockerfile"| S6{"6. Docker Validation"}

    subgraph Hard["7 Hard Blocking Gates (Fail-Closed)"]
        H1["G1 nop = 0.0 (feature fail, P2P pass)"]
        H2["G2 oracle = 1.0 (all tests pass)"]
        H3["G5 3x Repeatability"]
        H4["G6 Offline Hygiene & No Leaks"]
        H5["G7 Behavioral Novelty vs origin/main"]
    end

    subgraph Diag["4 Scored Diagnostic Gates (Evidence)"]
        D1["G3 7-Op AST Mutation Score"]
        D2["G4 LLM Spec-Alignment Judge"]
        D3["G8b K-Attempt Spec-Only Solvability"]
        D4["G8c Alternative-Solution Check"]
    end

    S6 --> Hard
    Hard -->|"Pass all"| Diag
    Hard -->|"Any failure"| Rej
    Diag --> S7["7. Evidence Report & Rich TUI"]
```

### User & Judge Flow

```mermaid
flowchart LR
    A["1. Clone & Install (.venv + Docker)"] --> B["2. Run Factory (factory run or ./scripts/demo.sh)"]
    B --> C["3. Inspect Live Dashboard (factory tui)"]
    C --> D["4. Verify Evidence (factory report)"]
    D --> E["5. Independent Harbor Check (harbor run -a nop / -a oracle)"]
```

---

## Quality Gate Matrix (`G0`–`G8c`)

| Gate | Tier | What It Verifies |
|---|---|---|
| `G0` Baseline | **Hard Blocking** | Unmodified repo builds and passes all `2,434` tests `3/3` times with `0` flakes. |
| `G1` `nop` | **Hard Blocking** | Unpatched container scores `0.0` because feature tests fail (`AssertionError` / missing symbol) while `pass_to_pass` regressions pass. |
| `G2` `oracle` | **Hard Blocking** | Reference patch in `solution/solve.sh` applies cleanly and scores `1.0` (all feature + regression tests pass). |
| `G5` Repeatability | **Hard Blocking** | `nop` (`0.0`) and `oracle` (`1.0`) produce identical results across `3×` consecutive runs. |
| `G6` Hygiene | **Hard Blocking** | No network calls, no solution/test leakage in `instruction.md` or `Dockerfile`, clean git diff. |
| `G7` Novelty | **Hard Blocking** | Feature is absent from upstream (`origin/main`) both lexically and behaviorally in Docker. |
| `G8` Variation | **Hard Blocking** | Enforces 1 distinct task per change bucket (`new_rule`, `config_defaults`, `feature_interaction`, `validation_semantics`, `output_formatting`). |
| `G3` AST Mutation | **Scored Diagnostic** | Applies 7 AST mutation operators (`stmt_delete`, `arg_drop`, `bool_op_swap`, `bool_negate`, `cmp_flip`, `const_delta`, `return_none`) inside Docker and logs kill ratio. |
| `G4` LLM Spec Judge | **Scored Diagnostic** | Evaluates requirement coverage and test-to-spec traceability (`--strict-judge` promotes to blocking). |
| `G8b` Solvability | **Scored Diagnostic** | Runs `K`-attempt spec-only solver seeing only `instruction.md` (`--strict-solvability` promotes to blocking). |
| `G8c` Alt-Solution | **Scored Diagnostic** | Checks whether tests over-constrain implementation details vs. valid alternative designs. |

---

## Clean Linux `x86_64` Validation Results (`runs/submission_5/`)

Run on `linux/x86_64` with **0 manual task edits** (`Harbor 0.25.0`, `Docker 29.9.0`, model `gemini-flash-lite-latest`):
- **Funnel:** `20` proposed → `4` rejected by `G8_variation` → `17` authored → **5 winning Stage-6 tasks** (1 per bucket).
- **Hard Gates:** **5/5** pass all hard blocking gates (`G1 nop 0.0`, `G2 oracle 1.0`, `G5 3×`, `G6 hygiene`, `G7 upstream novelty`).
- **Scored Diagnostics:** `G3` AST mutation **33%–80%** (avg **63%**, `2/5 ≥ 70%`); `G4` LLM judge **5/5** evaluated (`2/5` strict pass); `G8b` solvability `4/5` solved (`0/2` to `2/2`); `G8c` `2/5` pass, `3/5` warn.

| Task | Bucket | `G1` nop | `G2` oracle | `G3` Mutation | `G4` LLM Judge | `G5` 3× | `G6` | `G7` | `G8b` Solvability | `G8c` Alt-Sol |
|---|---|---|---|---|---|---|---|---|---|---|
| `default-map-file-loader` | `config_defaults` | `0.0` PASS | `1.0` PASS | `80%` (`12/15`) | FAIL | PASS | PASS | PASS | `1/2` (`50%`) | WARN |
| `table-output-formatter` | `output_formatting` | `0.0` PASS | `1.0` PASS | `73%` (`11/15`) | FAIL | PASS | PASS | PASS | `2/2` (`100%`) | PASS |
| `command-alias-resolution` | `new_rule` | `0.0` PASS | `1.0` PASS | `67%` (`10/15`) | PASS | PASS | PASS | PASS | `0/2` (`0%`) | WARN |
| `context-parameter-source-chaining` | `feature_interaction` | `0.0` PASS | `1.0` PASS | `60%` (`9/15`) | PASS | PASS | PASS | PASS | `2/2` (`100%`) | WARN |
| `file-permission-mode-validation` | `validation_semantics` | `0.0` PASS | `1.0` PASS | `33%` (`5/15`) | FAIL | PASS | PASS | PASS | `2/2` (`100%`) | PASS |

---

## Quick Start

### Prerequisites
- **Python 3.12+** (`harbor==0.25.*` requires `>=3.12`)
- **Git**
- **Docker** (running daemon; `linux/amd64` / `linux/x86_64` recommended; on Arch/Omarchy ensure `docker-compose` and `docker-buildx` are installed)

### 1. Install
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.lock
pip install --no-deps -e .
```

Verify the CLI and pipeline test suite (`80 passed`):
```bash
harbor --version
factory --help
pytest -q
```

### 2. Configure Model Access (Environment Variables Only)
The factory uses an OpenAI-compatible interface (works with local Ollama or hosted APIs):
```bash
export OPENAI_BASE_URL="http://localhost:11434/v1"   # or hosted OpenAI-compatible endpoint
export OPENAI_API_KEY="ollama"                       # or your API key
export MODEL_NAME="qwen2.5-coder:14b"
```

### 3. Run the Pipeline
Clone `pallets/click` with its `origin` remote (required for `G7` upstream novelty checks against `origin/main`):
```bash
git clone https://github.com/pallets/click repos/click
factory run \
  --repo repos/click \
  --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
  --n 5 \
  --seed 42 \
  --out runs/latest
```

### 4. Validate Tasks with Harbor or `factory validate`
```bash
# Direct Harbor 0.25.x verification on any generated task folder:
harbor run -p <task_dir> -a nop -k 1 -o runs/val_nop --no-delete -y       # Expected: 0.0 (feature tests fail, regressions pass)
harbor run -p <task_dir> -a oracle -k 1 -o runs/val_oracle --no-delete -y # Expected: 1.0 (all feature + regression tests pass)

# Full quality-gate validation (G1–G8c):
factory validate --task <task_dir> --out runs/val/<task> \
  --with-mutation --with-flakiness --with-solvability --with-alt-solution
```

### 5. Offline Reproducible Demo (No API Key Required)
Replay cached LLM responses deterministically with `./scripts/demo.sh` (profiling, Harbor Docker validation, and `factory report` still run for real):
```bash
./scripts/demo.sh runs/submission_5/llm_cache runs/demo_replay
```
If the run requests any prompt/commit not present in `manifest.json`, replay fails closed with exit code `2`.

### 6. Inspect Runs with the Rich TUI & Evidence Report
```bash
factory tui --out runs/submission_5          # Interactive live dashboard (? for keybindings)
factory tui --out runs/submission_5 --once   # Single non-interactive snapshot
factory report --out runs/submission_5       # Generate Markdown scorecard (REPORT.md)
```

| Key | Action |
|---|---|
| `↑`/`↓`, `j`/`k` | Select task |
| `Tab`, `←`/`→`, `1`–`5` | Switch inspector tab: `Spec`, `Diff`, `Gates & Tests`, `Guards`, `Log` |
| `PgUp`/`PgDn`, `Space`/`b`, `Home`/`End` | Scroll current view |
| `?` / `r` / `q` | Help / Reload / Quit |

### 7. Run in Docker, Codespaces or the Browser

**GitHub Codespaces (nothing to install).** The devcontainer gives you Python 3.12 and its own Docker daemon, then installs the pinned dependencies and prepares `pallets/click` at the pinned commit (`scripts/setup-dev.sh`):

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/santhoshkumar0918/innodata-coding-task-factory?quickstart=1)

```bash
factory --help          # .venv is already on PATH
./scripts/demo.sh runs/submission_5/llm_cache runs/demo_replay   # needs the run folder, see section 5
```
Add `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `MODEL_NAME` (and `JUDGE_*`) as Codespaces secrets; they appear as environment variables. Codespaces has a monthly free allowance for personal accounts; check GitHub's current limits.

**Docker image.** The image holds the `factory` CLI, Harbor 0.25.0 and the Docker client. It uses the host's Docker daemon (Harbor runs one container per task), so mount the socket and mount the working directory at the *same path* so Harbor's bind mounts resolve on the host. Linux, macOS and WSL2:
```bash
docker build -t task-factory .
alias factory-docker='docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD":"$PWD" -w "$PWD" --env-file .env task-factory'

factory-docker tui --out runs/submission_5        # inspect a finished run
factory-docker report --out runs/submission_5

# full pipeline: prepare click once, then run
docker run --rm -v "$PWD":"$PWD" -w "$PWD" --entrypoint /opt/factory/scripts/setup-click.sh task-factory
factory-docker run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 5 --out runs/latest \
  --pytest-bin "$PWD/repos/.click-venv/bin/pytest"
```
`--env-file .env` expects the file from `.env.example`; drop the flag if you export variables another way.

**Live terminal in the browser.** `deploy/space/` serves the read-only `factory tui` dashboard over the web (ttyd) from a finished run, for a Hugging Face Space (Docker SDK). It shows recorded results and does not run the pipeline.
```bash
scripts/build-space.sh runs/submission_5          # assembles build/space (no llm_cache, refuses credential-like strings)
docker build -t task-factory-viewer build/space
docker run --rm -p 7860:7860 task-factory-viewer  # http://localhost:7860
```
To publish it, create a Space with the **Docker** SDK on huggingface.co, clone it, copy the contents of `build/space/` in, then commit and push (Hugging Face asks for an access token as the password).

The static overview page in `site/` is deployed to GitHub Pages by `.github/workflows/pages.yml`.

---

## Command Access & Fail-Closed Behavior

| Command | Network | Model Endpoint | On Missing Access | Opt-Out Flag |
|---|---|---|---|---|
| `harbor run -a nop` / `-a oracle` | Yes (Docker image build) | No | Docker build error | None |
| `factory validate` | Yes (Docker build) | Yes (`JUDGE_*` / `OPENAI_*` / Ollama) | `G4` fails closed | `--skip-llm-judge` (structural check only) |
| `factory run` | Yes (Docker + `git fetch origin main`) | Yes (`OPENAI_*` / Ollama) | Exits `1` before LLM calls | `--no-fetch` (uses local `origin/main`) |
| `factory run --replay <cache>` | Yes (Docker + `git fetch origin main`) | **No** | Exits `2` on cache miss | `--no-fetch` |

---

## Generated Task Package Structure (Harbor `0.25.x`)

```text
<task-name>/
├── instruction.md          # ONLY file visible to the evaluated AI agent
├── task.toml               # schema_version, base_commit, verifier/environment config
├── environment/Dockerfile  # Pinned Python + bash + click at base_commit (no tests/, no solution/)
├── solution/solve.sh       # Reference patch applied via git apply
└── tests/
    ├── test.sh             # Deterministic pytest runner -> /logs/verifier/reward.txt
    ├── fail_to_pass.json   # New feature tests
    └── pass_to_pass.json   # Existing regression tests
```

---

## Repository Layout & Declared Tools

- **`src/task_factory/`** — CLI (`cli.py`), Rich TUI (`tui.py`), `profile/`, `map/`, `propose/`, `author/`, `gates/`, `harbor/`, `harness/`, `llm/`, `report/`
- **`tests/`** — `80` automated unit & integration tests (`pytest -q`)
- **`scripts/demo.sh`** — one-command offline replay & report script
- **`docs/`** — Project Brief, background research, and engineering notes
- **`pyproject.toml` & `requirements.lock`** — Python `>=3.12`, `harbor==0.25.*`, `openai`, `pydantic`, `python-dotenv`, `rich`
- **Target Repository:** `pallets/click` (`BSD-3-Clause`, pinned at `8.5.1` / `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
