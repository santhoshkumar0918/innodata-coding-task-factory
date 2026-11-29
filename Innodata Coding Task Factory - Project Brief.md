# Innodata AI Hackathon, Track 1 "Coding Task Factory": Project Brief for the Build Agent

Written 2026-11-29. Read this document first. It is the source of truth for rules, decisions, plan and open questions. The companion file `Innodata coding task factory research.md` is background research. Section 11 says exactly which parts of that file still apply and which are superseded.

Conventions used here:
- **[GUIDE]** = stated in the organizers' Participant Guide (primary source, copied from the team lead's attachment).
- **[HARBOR-DOCS]** = read from Harbor's public docs during research.
- **[DECISION]** = chosen by us; can be changed with the team lead's approval.
- **[UNVERIFIED]** = believed but not confirmed. Verify before relying on it.
- **[ASSUMPTION]** = a working guess that needs confirmation from organizers or by experiment.

---

## 1. The mission in one paragraph

Build an automated **task factory pipeline** (not hand-crafted tasks) that reads a local clone of one supplied open-source repository, pinned at a real commit where all existing tests pass, and continuously produces **realistic new feature-development task packages** in **Harbor v0.25.x** format. Each task package must be validated by Harbor's `nop` and `oracle` runs inside Docker, with supporting evidence (logs, metrics, failure cases, ideally mutation testing). From one repository the factory must produce **5 distinct, substantively different tasks**. The team presents live if it reaches the finals on **December 20**. [GUIDE]

## 2. Hard rules from the Participant Guide [GUIDE]

**Scope**
- Tasks must be **new feature development or changes to existing behaviour**.
- **Bug-fix tasks are out of scope.**
- **Tasks cannot start from a modified repository.** Every task starts from a real commit of the chosen repo where all existing tests pass.
- **Generated features must not exist upstream.**
- The factory must produce **5 distinct tasks from a single repository**. They must differ in behaviour, rules or interactions. Rewording or renaming is not variation.
- Out of scope: tasks that create or exploit vulnerabilities, malicious code, or tests needing external network access or real credentials. Security-related features are allowed if they are ordinary feature development.

**Repository (choose exactly ONE)**

| Repo | Language | Domain | Test runner | Dev commands |
|---|---|---|---|---|
| `pallets/click` | Python | CLI toolkit | pytest | `pip install -e .` and `pytest` |
| `colinhacks/zod` | JS/TS | Schema validation | vitest | Node.js, `pnpm install && pnpm build`, `vitest` |
| `open-source-parsers/jsoncpp` | C++ | JSON library | CMake + ctest | C++ compiler, CMake, `ctest` |

Arbitrary repositories, and projects built in Django, Flask, FastAPI, React, Java or Kotlin, are not permitted.

**Starting commit**
- A real, recent, stable commit (a release tag is ideal). The repo must build and pass its existing tests at that commit.
- The full **40-character commit hash** must be recorded in `task.toml` under `base_commit`.

**Pipeline language:** any (Python suggested). But every generated task must run with the chosen repo's own language, dependencies and test runner.

**Local environment:** Docker running; Harbor CLI 0.25.x on PATH (`pip install "harbor==0.25.*"`); Git installed. Harbor builds every task environment and runs all tests inside Docker.

**Model use:** any coding agents or models are allowed, but all tools and models must be declared in the technical documentation. Model API access is "maintained within event usage limits with keys kept in environment variables". Keys must never be committed.

**Team:** 1 to 4 people.

## 3. Task package specification [GUIDE]

Each task is one folder with five components:

```
<task-name>/
├── instruction.md      # complete requirement doc; the ONLY file visible to the AI system being evaluated
├── task.toml           # metadata incl. repository details, base_commit (40-char), licensing
├── environment/
│   └── Dockerfile      # builds the repo at the recorded commit
├── solution/           # reference implementation, provided as a code patch
└── tests/
    ├── (new feature tests, test runners)
    ├── fail_to_pass.json   # SWE-bench style: feature tests that must fail before and pass after
    └── pass_to_pass.json   # SWE-bench style: existing regression tests that must always pass
```

Harbor mechanics seen in the public docs [HARBOR-DOCS]:
- A Harbor task is "an instruction, environment, and test script". Generic layout: `instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh`, `tests/test.sh`.
- `tests/test.sh` must write a numeric reward to `/logs/verifier/reward.txt` (binary 1/0 for simple tasks). `/logs/verifier/reward.json` supports multi-metric rewards, with the schema undocumented in what I read.
- The Dockerfile image **must include `bash`**. Input files must be explicitly copied in. Pin base image versions.
- Documented `task.toml` fields: `version = "1.0"`; `[metadata]` (author_name, author_email, difficulty, category, tags, optional); `[verifier]` (`timeout_sec`, default 600); `[agent]` (`timeout_sec`, default 600); `[environment]` (`build_timeout_sec` 600, `cpus` 1, `memory_mb` 2048, `storage_mb` 10240, `gpus` 0, `allow_internet` default true, optional `docker_image`).
- `harbor run -p <task> -a oracle` applies the reference solution (`solve.sh`) and should give reward 1. `nop` is a no-op baseline agent. A `.harborignore` file inside `tests/` or `solution/` excludes local files from upload.
- Install and usage: `uv tool install harbor` per the Harbor site; the guide requires `pip install "harbor==0.25.*"`. Check with `harbor --version`.

**[UNVERIFIED] / to check on the installed 0.25.x**
- Docs disagree on `harbor task init` vs `harbor tasks init`. Run `harbor --help`.
- Where `base_commit` and licensing belong inside `task.toml` (no documented field found). Check a sample task, `harbor task init --include-standard-metadata`, or ask organizers.
- How `tests/` and `solution/` are mounted and hidden from the agent. Never `COPY` them into the image. Rely on Harbor's mechanism and verify by inspecting a running container (`harbor task start-env`).
- Whether the reward rules in section 4 are computed by Harbor or must be implemented in our `tests/test.sh` (see Open Questions). The safe assumption is that **our `test.sh` implements them** and writes the reward file.
- `harbor tasks check` runs LLM-based quality checks (default model names are Anthropic's: sonnet/opus/haiku), so it is not free. Treat as optional.

## 4. Validation matrix and grading [GUIDE]

Harbor runs two standard passes inside isolated Docker containers:

| Pass | Command | Meaning | Expected reward |
|---|---|---|---|
| Baseline (`nop`) | `harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y` | Repo untouched. Feature tests fail, regression tests pass. | **0.0** |
| Oracle | `harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y` | Reference implementation applied. All feature and regression tests pass. | **1.0** |

Reward computation: if **any regression test fails, reward = 0.0**. If **all feature tests pass, reward = 1.0**. Otherwise the reward is the **share of passing feature tests**. A **null reward means an environmental crash** (treated as a failure of the package).

Implication: for `nop`, the 0.0 must come from feature tests failing (reward is a share of passing feature tests, and zero passing gives 0.0) while regression tests still pass. A task where `nop` reward is 0.0 because regression tests fail is **invalid**, and the pipeline must tell these two cases apart (check the log, not just the number).

## 5. Judging and deliverables

**Judging criteria [GUIDE]**
1. **Implementation & Repeatability.** Judges run submissions in a **standardized Docker environment**. "Automated pipeline reliability takes precedence over manual output corrections."
2. **Validity & Validation Evidence.** Strict adherence to the validation matrix and test-suite integrity.
3. **Task Quality & Novelty.** Feature realisticness, requirement clarity, meaningful task variation.

Weights are not given in the guide. A session summary the team lead pasted lists five areas with weights (Implementation & Repeatability 25%, Validity & Evidence 25%, Task Variation 20%, Originality 15%, Practical Impact & Communication 15%) that do **not** match the guide's three criteria. Plan for the guide, treat the five-area weights as a hint about emphasis, and ask organizers which is authoritative.

**Deliverables [GUIDE]** (five components)
1. **Runnable source code**: clean repo with complete setup and run instructions.
2. **Sample outputs**: inspectable task packages tagged to starting commits.
3. **Validation evidence**: test logs, execution metrics, failure cases, documented manual fixes. **Mutation testing** (proving tests detect deliberately broken implementations) is **strongly recommended**.
4. **Technical explanation**: design decisions, core assumptions, reused components, model choices, task variation strategies. All tools and models must be declared.
5. **Walkthrough demo video** of the pipeline running end to end.

Finalists present live on **December 20, 2026**. The submission deadline and the idea-deck deadline are **not yet known** (see Open Questions).

## 6. Repository and commit decision [DECISION]

**Repo: `pallets/click`.** Reasons:
- Pure Python: identical behaviour on macOS arm64 and Linux x86_64, no native build.
- Simplest test loop (`pip install -e .` and `pytest`).
- Python mutation testing is mature (mutmut; see section 9).
- zod needs a pnpm build plus vitest; jsoncpp needs C++ compilation that is slow under x86 emulation on Macs.

**Candidate starting commit: click release 8.5.1.**
- Annotated tag. The tag object hash is `57292a92a56908efe3fd1e5bfaaea4a658181aa8`, which is NOT a commit.
- **The commit hash to use as `base_commit` is `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`** (the peeled `refs/tags/8.5.1^{}` entry, retrieved with `git ls-remote --tags https://github.com/pallets/click` on 2026-11-29).
- Earlier release for comparison: 8.5.0 commit `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. `HEAD` of the default branch at lookup time was `08b803cf32ceb2ae6a772c62d5da42757a897d44`.
- **MUST be verified before use:** clone, `git checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, `pip install -e .` plus test dependencies, run `pytest` three times. All must pass at this commit. Record the Python version used. If it fails or is flaky, choose another release tag and repeat. Always record the peeled commit hash, never the tag-object hash.

## 7. Pipeline design [DECISION]

The earlier "mask an existing feature" and "bug injection" designs are **forbidden by the guide**. The factory must author genuinely new features on an unmodified repo.

### Stages

1. **Profile.** Build the environment image at the pinned commit. Run the full suite 3 times (random order if possible). Record the set of stable passing tests (becomes `pass_to_pass.json`), runtimes, and quarantine flaky tests. Abort if the baseline is not green.
2. **Map.** Extract the public API and existing feature patterns of the repo (AST/`inspect`, docs, existing tests). Output: an inventory of extension points, e.g. for click: options and arguments, parameter types and callbacks, help and usage formatting, shell completion, command groups and context handling.
3. **Propose.** A model proposes candidate new features grounded in the map. Each candidate states: behaviour, rules, interactions with existing features, expected touched modules.
4. **Novelty and distinctness guard.**
   - **Not-upstream check:** reject candidates whose names or behaviour already exist in the repo at the base commit, in upstream's latest code, or in its changelog/issues. Use code search plus embedding similarity. Fail closed.
   - **Variation check:** bucket candidates by what they change (a new rule, an interaction between existing features, an output or format behaviour, validation or error semantics, configuration or defaults). Select 5 candidates that are pairwise distinct: low embedding similarity of requirements, different touched code, and disjoint feature tests. Renames and rewordings do not count.
5. **Author, spec-first.** (a) Write `instruction.md` (clear, achievable, no implementation leakage, defines names and interfaces the tests rely on). (b) Write the feature tests **from the spec only**. (c) Implement the reference patch until feature tests pass and the full existing suite still passes. Writing tests before the implementation counters the documented "tests too narrow or wide" failure.
6. **Validate** (gates below).
7. **Package and report.** Emit the Harbor package, a per-task evidence report, and a run-level summary. Log every rejected candidate with the reason (the guide asks for failure cases and documented manual fixes).

### Validation gates (each writes a record into the evidence report)

| Gate | Check | Maps to |
|---|---|---|
| G0 Baseline | Existing suite passes at `base_commit`, 3 runs | Guide: starts from passing commit |
| G1 Nop | `nop` run: reward 0.0, with feature tests failing and regression tests passing (inspect the log) | Validation matrix |
| G2 Oracle | `oracle` run: reward 1.0, all feature and regression tests pass | Validation matrix |
| G3 Mutation | Mutate the reference diff; feature tests must kill a stated share of non-equivalent mutants. Start threshold 70% **[our own suggestion, tune on pilots]** | "Tests detect broken implementations" |
| G4 Spec-test alignment | Every test assertion must be derivable from `instruction.md`; each numbered requirement maps to at least one test. Use a second model (different family) as judge plus a human spot check | Task Quality and clarity |
| G5 Flakiness | Oracle and nop repeated 3 times, identical outcomes | Repeatability |
| G6 Leakage and hygiene | Spec contains no reference code or test names that give away the solution. Dockerfile does not copy `tests/` or `solution/`. Image holds no copy of the solution. No network needed at test time | Test integrity |
| G7 Novelty | Feature absent from repo and upstream (stage 4) | Guide rule |
| G8 Variation | Pairwise distinctness across the 5 tasks | Guide rule |

Optional extra: a **blind solver check**. Run a coding agent on `instruction.md` only; if it fails because of an unspecified detail, flag the spec as underspecified. Useful, but costs model calls.

### Task-package details to implement
- `tests/test.sh` runs feature and regression tests, reads `fail_to_pass.json` and `pass_to_pass.json`, computes the reward exactly as in section 4, and writes `/logs/verifier/reward.txt`. Use `pytest` with deterministic options and no network.
- `solution/` holds the reference patch (apply with `git apply` in `solve.sh` as Harbor requires).
- `environment/Dockerfile`: pinned base image with bash, Python version matching the repo, clone or copy the repo at the exact commit, install the repo and test deps, strip future git objects if the repo is cloned (e.g. shallow clone of that commit only) so an agent cannot read later upstream history.
- `task.toml`: `version`, metadata, timeouts and resources as documented, plus `base_commit` (40 chars), repository URL and licence (click is BSD-3-Clause per general knowledge **[UNVERIFIED]**, confirm from the repo's LICENSE file).
- Set `allow_internet = false` for the verifier environment if Harbor supports it for tests.

## 8. Models and tooling [DECISION, with open question]

- The team lead's preference is **free or open-source tools only**. The guide says model API access is provided within event usage limits, and the idea-deck template text mentions organizer-provided Claude Code subscriptions and event credits. **Open question: what is actually provided?**
- Make the pipeline **provider-agnostic**: one OpenAI-compatible client layer (for example LiteLLM, MIT) that can use event-provided keys from environment variables **or** a local Ollama endpoint. Never commit keys. Every model used must be declared in the technical document.
- Local model options from the research **[UNVERIFIED, read model cards and licences]**: `qwen2.5-coder:14b`, `granite4.2:8b`, `gpt-oss-20b` on a 16GB machine; Devstral Small 2 or Qwen3-Coder-30B-A3B on 24GB+. **Ollama defaults to a 2k context window**; set it explicitly (for example `OLLAMA_NUM_CTX=65536` or in the model options). A small local model is weaker at writing correct reference patches than a frontier model; expect to lean on gates and retries.
- Python tooling: pytest, pytest-randomly, pytest-xdist, coverage.py, mutmut (mutmut's mtime cache breaks after rebases; reset between runs), tree-sitter or stdlib `ast`, sentence-transformers or scikit-learn for similarity, SQLite for the task store, Typer or argparse for the CLI, an optional small FastAPI or Streamlit dashboard. All believed free; licences **[UNVERIFIED]**.
- Reuse is allowed but must be declared. Candidate components: SWE-bench-style `fail_to_pass`/`pass_to_pass` conventions, mini-swe-agent (MIT) for blind-solver runs.

## 9. Machines and environment setup [ASSUMPTIONS]

The team has three machines: two Macs and one ASUS TUF F15 running Omarchy (Arch-based Linux). Exact specs are unknown.

- **Judges run in a standardized Docker environment**, most likely x86_64 Linux **[ASSUMPTION]**. The Linux laptop is the **reference runner**: the final acceptance run of the whole pipeline must pass there from a fresh clone.
- On the Macs, build and test with `--platform linux/amd64` at least before submission to catch architecture differences. click is pure Python, so risk is low.
- Docker on Omarchy: install `docker`, enable the service (`sudo systemctl enable --now docker`), add the user to the `docker` group. On Macs: Docker Desktop or OrbStack. Confirm `docker run hello-world` works on all three.
- Setup checklist per machine: Python 3.11+ (match the pinned environment), `git`, `docker`, `pip install "harbor==0.25.*"`, `harbor --version`, a local clone of `pallets/click` checked out at the commit in section 6.
- First smoke test: `harbor task init hello` (or `harbor tasks init hello`), then `harbor run -p hello -a oracle` and `-a nop`, to learn the loop before building anything.

## 10. Build plan

Deadlines are unknown. The finalist presentation is December 20, so assume the submission is earlier. Re-plan once the dates are confirmed. Suggested order:

| Phase | Work | Done when |
|---|---|---|
| 0. Setup (day 1) | Machines ready, Harbor installed, click verified green at the chosen commit, smoke-test Harbor task | `nop` and `oracle` run on a hello task on all three machines |
| 1. One task by hand (days 1-3) | Hand-build one complete click feature task in the exact package layout. Make `nop` give 0.0 and `oracle` give 1.0 | The package passes both Harbor commands on the Linux runner |
| 2. Harness (days 3-6) | Profile stage, package writer, `test.sh` generator, nop/oracle runner with log inspection, evidence report | A command validates a package end to end |
| 3. Generation (days 5-10) | Map, propose, novelty and variation guards, spec-first author loop with retries | The pipeline produces candidate tasks without manual steps |
| 4. Hardening (days 8-14) | Mutation gate, spec-alignment judge, flakiness and leakage gates, rejected-candidate log | Gates run automatically and produce the evidence report |
| 5. Output (days 12-16) | Generate the 5 final distinct tasks; document any manual fixes honestly | 5 tasks, each passing `nop`=0.0 and `oracle`=1.0 |
| 6. Submission (days 14-18) | README with setup and run commands, technical explanation, declared tools and models, demo video, fresh-clone run on the Linux reference runner in a standardized Docker setup | Judges' style run works from scratch |

Principles:
- **Automated reliability beats manual polish.** The guide says pipeline reliability takes precedence over manual output corrections. Manual fixes are allowed only if documented, and the fewer the better.
- A smaller number of fully validated tasks beats many unvalidated ones, but the guide requires **5 distinct tasks**.
- Build the evidence report early: it is the product the judges inspect.

## 11. How to use the research report (`Innodata coding task factory research.md`)

**Still valid (use it):**
- The landscape of existing benchmarks and pipelines (SWE-bench family, FEA-Bench, FeatBench, NoCode-bench, FeatureBench, SWE-smith, R2E-Gym) and the `fail_to_pass` / `pass_to_pass` convention.
- Documented failure modes: tests too narrow or too wide, underspecified requirements, solution leakage (web lookup, git history), flaky tests, contamination, tests that pass without being mergeable.
- The validation-gate ideas: mutation testing, flakiness reruns, hygiene, difficulty tiering.
- The free-tooling and local-model notes, with their caveats.

**Superseded (do NOT follow):**
- The recommended "mask an existing feature" design, the "bug injection" lane, and any plan that starts a task from a modified repository. These violate the guide.
- The idea that all three repos or multiple language adapters are needed. Only one repo is required.
- The assumed task-interface schema. Harbor's real layout (section 3) replaces it.
- The assumed judging weights. See section 5.
- The "Hack2skill page was unreadable" caveats: the Participant Guide now provides the rules.

**Evidence caveats carried over:** several 2026 papers and blog posts were read through a summarizing fetch tool and licences were often unverified. Spot-check any number you plan to quote.

## 12. Open questions to resolve (priority order)

1. **Deadlines:** idea-deck due date, final submission deadline, timezone.
2. **Models:** what API access, subscriptions or credits do organizers provide, and with what limits? May the pipeline call hosted models during judging, or must it run offline or with judges' keys?
3. **Reward computation:** does Harbor or our `test.sh` compute the reward from `fail_to_pass.json` and `pass_to_pass.json`? Is there a sample task or validator?
4. **`task.toml` schema:** exact fields for `base_commit`, repository details and licensing.
5. **Judging weights:** the guide lists three criteria without weights. Which is authoritative?
6. **Judge environment:** CPU architecture, Docker resources, time limits, whether network is available at generation time (the pipeline may need to clone upstream for the novelty check).
7. **Variation:** does "5 distinct tasks" mean 5 packages from a single run of the pipeline? Are example tasks provided?
8. **Team size and roles:** 3 or 4 people? Confirm.
9. **Hardware:** specs of the TUF F15 (RAM, GPU/VRAM) and the Macs (chip, RAM), which decide what local models are practical.
10. **Licence:** confirm click's licence and that derived task packages may be shared.

## 13. Risks

| Risk | Mitigation |
|---|---|
| Baseline fails or is flaky at the chosen commit | Verify in phase 0; choose another release tag; quarantine flaky tests and record them |
| Model writes weak specs, tests or reference patches | Spec-first order, retries, gates G3 and G4, optional stronger event-provided model, human review documented |
| New features overlap with upstream | Fail-closed novelty guard; pick features from areas upstream has not touched; check changelog |
| `nop` gives 0.0 for the wrong reason (regressions failing) | Gate G1 inspects the log and the pass/fail sets, not only the number |
| Tests too narrow or too wide | Spec-first tests, G4 alignment, G3 mutation, blind-solver check |
| Architecture mismatch between Mac and judge environment | Linux x86 reference runner and `amd64` builds before submission |
| Harbor behaviour differs from docs I read | Smoke-test in phase 0; read the installed `--help`; ask organizers |
| API keys leaked | Keys only in environment variables; `.gitignore`; no keys in logs or the evidence report |
| Time overrun | Cut order: dashboard, blind solver, difficulty tiers. Never cut G1, G2, mutation, or the 5-task requirement |

## 14. Source index

- Participant Guide (attachment, pasted text) and the Idea Submission deck PDF (template: Team Name, Team Leader, Problem Statement, Brief, Differentiation, Features, Flow diagram, Wireframes, Architecture, Technologies, Cost, Requirements).
- Harbor: https://www.harborframework.com/ , https://docs.harborframework.com/ , https://docs.harborframework.com/tasks/overview.md , https://docs.harborframework.com/tutorials/create-a-task.md , https://mintlify.com/harbor-framework/harbor/concepts/tasks , https://mintlify.com/harbor-framework/harbor/integrations/agents , https://www.mintlify.com/harbor-framework/harbor/cli/tasks , https://quesmaorg.github.io/harbor-workshop , source: https://github.com/laude-institute/harbor
- Repos: https://github.com/pallets/click , https://github.com/colinhacks/zod , https://github.com/open-source-parsers/jsoncpp
- Event: https://hack2skill.com/event/innodata (content loads client-side and could not be read by automated tools; open it in a browser).
- The Google Slides template and the Google Doc linked by the team lead could not be accessed from the research workspace; their content came through the attachments.
