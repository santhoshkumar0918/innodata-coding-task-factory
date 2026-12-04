# Architecture & Solution Guide — Innodata Coding Task Factory (Track 1)

> **For teammates:** Read this file first to understand what we are building, how it works end-to-end, and how our codebase is organized.

---

## 1. What Is This? (Simple Explanation)

### The Problem
How do you test whether an AI coding agent (like Claude Code, Cursor, or Devin) can actually build **brand-new software features** in a real codebase — without cheating, breaking existing code, or relying on vague instructions?

You give the AI a **task package**:
1. A real open-source repository inside an isolated **Docker container**.
2. A clear feature requirement (`instruction.md`) — **the only file the AI sees**.
3. Hidden tests that verify:
   - **New feature tests (`fail_to_pass`):** must **fail** before the feature is built, and **pass** after.
   - **Regression tests (`pass_to_pass`):** existing tests that must **always pass** (proving nothing was broken).

### What We Are Building
We are **not** hand-writing 5 tasks and calling it a day.
We are building an **automated Python Task Factory** (`factory run ...`) that takes **one pinned repository (`pallets/click`, release `8.5.1`)** and automatically generates, tests, mutates, and packages **5 distinct, substantively different new-feature task packages** in **Harbor 0.25.x** format.

### Non-Negotiable Hackathon Rules
- **Features only:** No bug-fix tasks.
- **Unmodified starting repo:** Every task starts from the exact, unmodified `base_commit` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) where all existing tests pass.
- **Not upstream:** Generated features must not already exist in `pallets/click` (at `base_commit` or in newer upstream commits).
- **5 distinct tasks:** Different behaviours, rules, or feature interactions — not rewordings or renames.
- **Automated Docker validation:** Every package must pass Harbor's `nop` run (reward `0.0` because feature tests fail, regressions pass) and `oracle` run (reward `1.0`), ideally with **mutation testing** proving the tests catch broken code.

---

## 2. Simple Diagram (High-Level Flow)

```mermaid
flowchart LR
    Repo["pallets/click\n(pinned at 8.5.1)"] --> Factory["Task Factory\n(Python Pipeline)"]
    LLM["LLM Layer\n(Ollama / API Keys)"] --> Factory
    Factory -->|"Generates 5 distinct\nnew-feature tasks"| Pkgs["5 Harbor 0.25.x\nTask Packages"]
    Pkgs --> Docker["Harbor + Docker\n(nop = 0.0, oracle = 1.0)"]
    Docker --> Gates["Quality Gates\n(Mutation, Flake, Leak)"]
    Gates --> Out["Submission Output\n(5 Packages + Evidence Report)"]
```

---

## 3. Detailed Technical Architecture

The factory is a **7-stage, fail-closed pipeline** written in **Python 3.12+**. Every stage writes structured JSON artifacts to a run directory (`runs/<run-id>/`) so runs are inspectable, resumable, and auditable. If any validation gate errors or cannot run, the candidate task is **rejected** (fail closed) and logged with the reason.

### Stage-by-Stage Breakdown

1. **Stage 1 — Profile (`profile/`)**
   - Builds the base Docker environment at `base_commit` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
   - Runs the existing `pallets/click` `pytest` suite **3 times** (random order where supported) to record stable passing tests (`pass_to_pass.json`), runtimes, and quarantine any flaky tests.
   - Aborts immediately if the baseline is not green.

2. **Stage 2 — Map (`map/`)**
   - Uses Python `ast` and `inspect` to extract `pallets/click`'s public API, decorators, parameter types, option/argument handlers, context/group mechanics, help formatting, and shell completion hooks.
   - Produces a structured **extension-point inventory** so feature proposals are grounded in real code seams.

3. **Stage 3 — Propose (`propose/`)**
   - Calls the provider-agnostic LLM layer (`llm/`) to propose candidate new features grounded in the Stage 2 map.
   - Each proposal specifies: behaviour, rules, interactions with existing features, touched modules, and variation bucket.

4. **Stage 4 — Novelty & Variation Guard (`propose/`)**
   - **Not-upstream check (fail closed):** Before proposing, the run fetches `--upstream-ref` (default `origin/main`) and builds a corpus from git objects: `src/` code and docs/changelog/README at both `base_commit` and the upstream tip, plus full commit messages in `base_commit..upstream`. A candidate is rejected if any declared new symbol (dotted name or its leaf, word-boundary match) appears in the code; prose and commit messages are matched only for identifier-like terms. If the clone, base commit or upstream ref cannot be read, the run aborts instead of skipping the check. The corpus metadata is written to `novelty_corpus.json`. Behaviour-level duplicates under a different name are not detected; see `TECH_DOC.md`.
   - **Variation check:** Buckets candidates across 5 distinct categories:
     1. New rule / option behaviour
     2. Feature interaction (e.g., groups, contexts, callbacks)
     3. Output / help / usage formatting
     4. Validation or error semantics
     5. Configuration / defaults / envvar handling
   - Selects **5 pairwise distinct candidates** (different buckets, low spec similarity, disjoint feature tests).

5. **Stage 5 — Spec-First Authoring (`author/`)**
   - **Step 5a (`instruction.md`):** Writes a clear, self-contained specification with numbered requirements (`R1`, `R2`, ...) and exact public interfaces, with **zero solution leakage**.
   - **Step 5b (`fail_to_pass` tests):** Writes feature tests **from `instruction.md` only** (before writing the patch), preventing "tests too narrow or too wide".
   - **Step 5c (`solution/solve.sh`):** Implements the reference patch in an isolated copy/worktree, verifies feature + regression tests pass, and exports a clean `git diff` applied via `git apply` in `solve.sh`.

6. **Stage 6 — Validation Gates G0–G8 (`gates/`)**
   - **G0 Baseline:** 3x green suite at `base_commit`.
   - **G1 Nop:** `harbor run -a nop` gives `0.0` **because feature tests fail while all regression tests pass** (inspects logs, not just the number).
   - **G2 Oracle:** `harbor run -a oracle` gives `1.0` (all feature + regression tests pass).
   - **G3 Mutation:** Built-in diff-scoped mutator (`gates/mutation.py`): applies single-line operator/boolean swaps (`==`/`!=`, `is None`/`is not None`, `in`/`not in`, `True`/`False`) to lines added by the reference patch, up to 15 mutants per file, and runs the feature tests inside Docker; feature tests must kill >= 70% of mutants.
   - **G4 Spec-Test Alignment:** Structural check that `instruction.md` has numbered requirements and `tests/test_feature.py` has `test_*` functions, then an LLM judge (prompt `g4-align-v2`, temperature `0`) that must confirm every requirement is tested and every test assertion is derivable from the spec. `factory validate` runs the judge by default using `JUDGE_*` env vars (falling back to the author model, with a warning); a judge error fails the gate. `--skip-llm-judge` runs the structural check only and records `llm_judged: false`.
   - **G5 Flakiness:** Repeats `nop` and `oracle` **3 times**; outcomes must be identical.
   - **G6 Leakage & Hygiene:** Scans `instruction.md` for leaked code/test names; verifies `environment/Dockerfile` never copies `tests/` or `solution/`, and checks `base_commit` is a 40-char SHA. (Future git history is excluded by the rendered Dockerfile's shallow single-commit fetch, not by G6. Network is not blocked at test time: Harbor 0.25's Docker provider rejects `no-network`, so packages use `network_mode = "public"`.)
   - **G7 Novelty** & **G8 Variation:** Verified from Stage 4.

7. **Stage 7 — Package & Report (`harbor/`, `report/`)**
   - Emits the 5 Harbor `0.25.x` task packages plus a per-task JSON evidence report and run-level summary (yield, flake rate, mutation scores, rejected candidates + reasons).

---

## 4. Detailed Technical Diagrams (Mermaid)

### A. End-to-End Pipeline & Fail-Closed Gates

```mermaid
flowchart TD
    Start["Start: factory run --repo repos/click --commit cf19179e... --n 5"] --> S1["Stage 1: Profile\n(3x pytest at base_commit -> pass_to_pass.json)"]
    S1 -->|"G0 Fail"| Abort["Abort Run"]
    S1 -->|"G0 Pass"| S2["Stage 2: Map\n(AST + inspect -> extension points)"]
    S2 --> S3["Stage 3: Propose\n(LLM generates candidate features)"]
    S3 --> S4["Stage 4: Novelty & Variation Guard\n(G7 Not-Upstream + G8 5 Distinct Buckets)"]
    S4 -->|"Overlap / Duplicate"| Reject["Log Rejected Candidate + Reason"]
    S4 -->|"5 Distinct Candidates"| S5["Stage 5: Spec-First Authoring\n1. instruction.md -> 2. tests from spec -> 3. solve.sh patch"]
    S5 --> G1["G1 Nop + G2 Oracle\n(Harbor Docker Runs)"]
    G1 -->|"Wrong 0.0 / Crash / Fail"| Reject
    G1 -->|"nop=0.0 (F2P fail, P2P pass)\noracle=1.0"| G3["G3 Mutation (diff-scoped >= 70%)\nG4 Spec Alignment\nG5 3x Flake + G6 Hygiene"]
    G3 -->|"Any Gate Fails"| Reject
    G3 -->|"All Gates Pass"| S7["Stage 7: Package & Evidence Report\n(5 Harbor Packages + JSON Logs)"]
```

### B. Harbor `0.25.x` Docker Validation & Reward Flow

```mermaid
sequenceDiagram
    participant F as Task Factory
    participant H as Harbor CLI (0.25.0)
    participant D as Docker Container (/app)
    participant V as Verifier (/tests/test.sh)

    Note over F,D: environment_mode = "shared", network_mode = "none" (test time)

    F->>H: harbor run -p <task> -a nop
    H->>D: Start container at unmodified base_commit
    H->>V: Mount /tests and run test.sh
    V->>D: Run pass_to_pass + fail_to_pass pytest
    D-->>V: P2P pass, F2P fail
    V-->>H: Write 0.0 to /logs/verifier/reward.txt
    H-->>F: Return reward 0.0 + logs (G1 verifies P2P passed)

    F->>H: harbor run -p <task> -a oracle
    H->>D: Start container at base_commit
    H->>D: Run solution/solve.sh (git apply reference patch)
    H->>V: Mount /tests and run test.sh
    V->>D: Run pass_to_pass + fail_to_pass pytest
    D-->>V: P2P pass, F2P pass
    V-->>H: Write 1.0 to /logs/verifier/reward.txt
    H-->>F: Return reward 1.0 + logs (G2 verified)
```

### C. Harbor Task Package Layout & Reward Formula

```text
<task-name>/
├── instruction.md          # ONLY file visible to the evaluated AI agent
├── task.toml               # schema_version = "1.4", [metadata].base_commit, [verifier].environment_mode = "shared"
├── environment/
│   └── Dockerfile          # Pinned Python + bash + click at base_commit (no tests/, no solution/, no future git)
├── solution/
│   └── solve.sh            # Applies reference patch via git apply
└── tests/
    ├── test.sh             # Runs pytest on fail_to_pass + pass_to_pass -> /logs/verifier/reward.txt
    ├── fail_to_pass.json   # New feature test nodeids
    └── pass_to_pass.json   # Baseline regression test nodeids
```

**Reward calculation inside `tests/test.sh`:**
- If **any** `pass_to_pass` regression test fails → `0.0`
- Else if **all** `fail_to_pass` feature tests pass → `1.0`
- Else → `passed_feature / total_feature` (`0.0` when all feature tests fail in `nop`)

---

## 5. Key Engineering Decisions

- **Target Repo (`pallets/click` @ `8.5.1`, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`):** Pure Python (identical on Mac `arm64` and Linux `x86_64`), fast `pytest` suite (`2433 passed` verified 3/3 times with 0 flaky tests), BSD-3-Clause licence, and a small pure-Python diff that suits line-level mutation testing.
- **Provider-Agnostic LLM Layer (`OPENAI_BASE_URL`, `OPENAI_API_KEY`, `MODEL_NAME`):** Works with both local **Ollama** (with explicit `num_ctx`) and event-provided API keys without code changes or committing secrets.
- **Codebase & `.workflows/` Ownership:**

```mermaid
flowchart LR
    CLI["cli-docs-builder\n(cli.py, pyproject.toml, README, ARCHITECTURE)"] --> Harness["harness-builder\n(harbor/, harness/, templates/)"]
    CLI --> Pipeline["pipeline-builder\n(llm/, profile/, map/, propose/, author/)"]
    Harness --> Gates["gates-builder\n(gates/, report/)"]
    Pipeline --> Gates
    Gates --> Review["code-review-agent\n(verdict)"]
    Review --> Commit["git-commit-agent\n(atomic commit + ANCHOR.md)"]
```

See [.workflows/AGENTS.md](.workflows/AGENTS.md) for ownership rules and [.workflows/ANCHOR.md](.workflows/ANCHOR.md) for current project state. Submission-facing design notes and limitations are in [TECH_DOC.md](TECH_DOC.md).
