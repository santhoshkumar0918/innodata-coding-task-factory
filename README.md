# Innodata Coding Task Factory (Track 1)

An automated **Coding Task Factory** that reads a pinned, unmodified open-source repository (`pallets/click`, release `8.5.1`) and generates **5 distinct, substantively different new-feature task packages** in **Harbor 0.25.x** format — each validated inside Docker with `nop` (`0.0`), `oracle` (`1.0`), repeatability reruns, and mutation testing.

> For deep technical architecture and internal pipeline diagrams, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Why This Matters

AI coding benchmarks often fail because tasks are hand-written, leak git history, test bug fixes instead of new features, or have weak tests that pass broken code.  
This factory solves that automatically with a **spec-first, fail-closed pipeline**:

- **New features only** — zero bug-fix tasks; every task starts from the unmodified `pallets/click` commit (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
- **Guaranteed not upstream** — fail-closed novelty check rejects features that already exist at `base_commit` or upstream.
- **5 distinct tasks** — forced across 5 different change categories (new rule, feature interaction, output/formatting, validation/error semantics, configuration/defaults).
- **Real Docker validation** — every task must pass Harbor `nop` (`0.0` *because* feature tests fail while regressions pass) and `oracle` (`1.0`), repeated 3x for zero flakiness.
- **Mutation-tested** — `mutmut` mutates the reference patch inside Docker to prove the generated feature tests catch broken implementations.
- **Provider-agnostic LLM layer** — works with local **Ollama** or event-provided OpenAI-compatible API keys via environment variables (no hardcoded keys).

---

## User & Judge Flow

```mermaid
flowchart LR
    A["1. Clone & Setup\n(.venv + Docker)"] --> B["2. Run Factory\n(factory run --repo ... --n 5)"]
    B --> C["3. Automated Generation\n(Profile -> Map -> Propose -> Author)"]
    C --> D["4. Fail-Closed Gates\n(nop=0.0, oracle=1.0, mutmut, 3x flake)"]
    D --> E["5. Inspect Output\n(5 Harbor Packages + Evidence JSON)"]
    E --> F["6. Verify with Harbor\n(harbor run -a nop / -a oracle)"]
```

---

## Quick Start

### Prerequisites
- Python **3.11+**
- **Git**
- **Docker** (running daemon; `linux/amd64` tested for final submission)

### 1. Install
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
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

### 3. Run the Factory *(Pipeline in active build — Phase 0 complete)*
```bash
factory run --repo repos/click --commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 5 --seed 42 --out runs/latest
```

### 4. Validate Any Generated Task Package with Harbor
```bash
harbor run -p <task_dir> -a nop -k 1 -o runs/val_nop --no-delete -y      # Expected: 0.0 (feature tests fail, regressions pass)
harbor run -p <task_dir> -a oracle -k 1 -o runs/val_oracle --no-delete -y # Expected: 1.0 (all feature + regression tests pass)
```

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
- **Tooling:** Python `3.11+`, `harbor==0.25.*`, Docker, `pytest`, `mutmut` (planned Phase 4), Python `ast`
- **Repository Layout:**
  - `src/task_factory/` — factory CLI and pipeline modules
  - `tests/` — factory unit & integration tests
  - `.workflows/` — agentic workflow routing (`AGENTS.md`), live state (`ANCHOR.md`), subagents, and skills
  - `ARCHITECTURE.md` — full technical architecture and Mermaid diagrams
