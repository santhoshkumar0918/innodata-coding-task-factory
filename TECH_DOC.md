# Technical Documentation — Innodata Coding Task Factory (Track 1)

## 1. Overview & Goal
The **Innodata Coding Task Factory** is an automated, fail-closed Python `3.11+` pipeline (`factory`) that inspects a pinned open-source repository (`pallets/click` `8.5.1`, peeled commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces **5 distinct, substantively different new-feature task packages** in **Harbor `0.25.x`** format.

---

## 2. Architecture & Pipeline Stages
See [ARCHITECTURE.md](ARCHITECTURE.md) for full Mermaid diagrams. In summary:

1. **Stage 1 — Profile (`src/task_factory/profile/profiler.py`):**
   - Runs the baseline `pytest` suite **3 times** at `base_commit`, quarantines any flaky tests, and writes `pass_to_pass.json` (`2434` stable passing tests on `pallets/click` `8.5.1`).
2. **Stage 2 — Map (`src/task_factory/map/mapper.py`):**
   - Parses `src/click` with Python `ast` to extract public modules, classes, functions, and extension seams (`17` modules, `367` symbols).
3. **Stage 3 & 4 — Propose & Guards (`src/task_factory/propose/{proposer,guards}.py`):**
   - Proposes candidate new features via the LLM layer, then enforces **G7 Novelty** (rejects features/symbols already present at `base_commit` or upstream) and **G8 Variation** across 5 distinct categories (`new_rule`, `feature_interaction`, `output_formatting`, `validation_semantics`, `config_defaults`), logging every rejected candidate.
4. **Stage 5 — Spec-First Authoring (`src/task_factory/author/author.py`):**
   - **5a (`instruction.md`):** Generates a self-contained feature spec with numbered requirements and zero solution/test leakage.
   - **5b (`test_feature.py`):** Generates standalone `pytest` tests strictly from `instruction.md` (before the patch).
   - **5c (`solution/solve.sh`):** Applies structured `search`/`replace` edits in an isolated `git worktree` (with AST syntax verification and indentation-tolerant unique-line fallback), then exports `git diff` into `solve.sh`.
5. **Stage 6 — Validation & Hardening Gates (`src/task_factory/harness/runner.py`, `src/task_factory/gates/`):**
   - **G1 Nop:** `harbor run -a nop` must return `0.0` *because* `fail_to_pass` fails while all `pass_to_pass` regressions pass.
   - **G2 Oracle:** `harbor run -a oracle` must return `1.0` (with up to 2 automated patch-repair retries from Docker `test-stdout.txt` logs).
   - **G3 Mutation:** Diff-scoped AST mutation inside Docker (`src/task_factory/gates/mutation.py`).
   - **G4 Spec Alignment:** Structural + LLM alignment check (`src/task_factory/gates/alignment.py`).
   - **G5 Flakiness:** 3x repeated `nop` and `oracle` runs (`src/task_factory/gates/flakiness.py`).
   - **G6 Hygiene:** Scans `instruction.md` and `environment/Dockerfile` for leakage or secrets (`src/task_factory/gates/hygiene.py`).
6. **Stage 7 — Package & Report (`src/task_factory/harbor/`, `src/task_factory/report/`):**
   - Writes Harbor `0.25.x` packages (`instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh`, `tests/{test.sh,fail_to_pass.json,pass_to_pass.json}`), per-task `evidence/*.json`, `run_summary.json`, and `factory report` (`EVIDENCE_REPORT.md`).

---

## 3. Declared Tools, Models & Environment
- **Target Repository:** `pallets/click` (`BSD-3-Clause`), commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (tag `8.5.1`).
- **Core Tooling:** Python `3.11+` (`3.12.13` / `3.13.12` / container `3.13`), `harbor==0.25.0`, Docker (`29.9.0` on `linux/x86_64`; Colima `29.5.2` on macOS `arm64` with `--platform linux/amd64` verified), `pytest==9.2.0`, `openai`, `pydantic`.
- **LLM Layer (`src/task_factory/llm/client.py`):** OpenAI-compatible `OpenAIChatBackend` configured solely via environment variables (`OPENAI_BASE_URL`, `OPENAI_API_KEY` / `OPENAI_API_KEYS` with 429 rotation, `MODEL_NAME`, `OLLAMA_NUM_CTX`).
  - **Phase 5 `linux/x86_64` 5/5 Validated Run:** `gemini-flash-lite-latest` (`https://generativelanguage.googleapis.com/v1beta/openai/`).
  - **NVIDIA NIM Evaluation Run (`arm64` macOS):** `nvidia/nemotron-3.5-super-vl-120b-a12b` (`https://integrate.api.nvidia.com/v1`).

---

## 4. Validation Results & Documented Manual Fixes
### A. Linux `x86_64` Reference Run (`gemini-flash-lite-latest`, `runs/final_5/`)
All **5/5** tasks passed `factory validate --with-mutation --with-flakiness`:
- `add-strict-option-conflict-rule` (`new_rule`): `nop=0.0`, `oracle=1.0` (`6/6`), `G3=13/15 (0.8667)`, `G4=Pass`, `G5=3x Pass`, `G6=Clean`
- `context-scoped-theme-defaults` (`config_defaults`): `nop=0.0`, `oracle=1.0` (`6/6`), `G3=8/10 (0.8000)`, `G4=Pass`, `G5=3x Pass`, `G6=Clean`
- `group-command-alias-interaction` (`feature_interaction`): `nop=0.0`, `oracle=1.0` (`7/7`), `G3=12/15 (0.8000)`, `G4=Pass`, `G5=3x Pass`, `G6=Clean`
- `interactive-prompt-type-validation` (`validation_semantics`): `nop=0.0`, `oracle=1.0` (`7/7`), `G3=3/3 (1.0000)`, `G4=Pass`, `G5=3x Pass`, `G6=Clean`
- `markdown-help-output-formatter` (`output_formatting`): `nop=0.0`, `oracle=1.0` (`7/7`), `G3=5/5 (1.0000)`, `G4=Pass`, `G5=3x Pass`, `G6=Clean`

**Manual fixes documented:** Subclass ordering below `HelpFormatter` in `formatting.py`, `Option.__init__` `conflicts_with` handling, standalone `CliRunner`/`visible_prompt_func` test fixtures, `prompt_with_validation` export, and `G6` signature line-wrapping (see `runs/final_5/EVIDENCE_REPORT.md` on the Linux reference runner).

### B. Known Limitations
- Patch authoring reliability depends heavily on the underlying model's ability to produce exact `search`/`replace` blocks across multi-file Python edits (`src/click/core.py` is 149 KB).
- On NVIDIA NIM's free `nvidia/nemotron-3.5-super-vl-120b-a12b` endpoint, partial oracle scores up to `0.8333` (`parameter-validation-pipeline`) were observed, but `0/5` tasks reached `1.0` fully autonomously without switching to a stronger coding model.
