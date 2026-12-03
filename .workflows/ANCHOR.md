# ANCHOR — Current Project State

> This file is state, not rules. Workflow rules and routing live in `.workflows/AGENTS.md` and `agents.md`.
> Update this file as meaningful chunks complete so a fresh agent can resume from it alone.

**Last updated:** 2026-12-03 18:26 IST — **Phase 5 Docker 3x + G3/G4/G6 complete (`5/5` valid in Docker `linux/x86_64`); `harbor run` CLI check pending `docker-compose`.** Generated `runs/final_5/EVIDENCE_REPORT.md`, `runs/final_5/run_summary.json`, `runs/final_5/evidence/*.json`, and updated `README.md` with declared model `gemini-flash-lite-latest` and honest manual fix notes.

## Read this first

1. `.workflows/ANCHOR.md` — this state file.
2. `.workflows/AGENTS.md` — workflow routing, ownership, closing sequence.
3. `agents.md` — standing hackathon rules & definition of done.
4. `ARCHITECTURE.md` — teammate-facing architecture, Mermaid diagrams, and solution overview.
5. `docs/` (gitignored locally) — `Innodata Coding Task Factory - Project Brief.md`, `Innodata coding task factory research.md`, and `NOTES.md`.

Then run `git log --oneline -5` and `git status --short` before trusting any claim.

## Last completed

- **Phase 4 hardening & quality gates (2026-11-29 21:17 IST):**
  - `68727f8` — `gates`: added G6 `check_hygiene`, G5 `check_flakiness`, G4 `check_spec_alignment`, and G3 `run_mutation_gate` (diff-scoped AST mutation inside Docker). Proof: `src/task_factory/gates/{hygiene,flakiness,alignment,mutation}.py`, `tests/test_gates_hardening.py`.
  - `cli`: wired G3–G6 into `factory validate` (`--with-mutation`, `--with-flakiness`) and read `base_commit` from `task.toml`. Proof: `src/task_factory/cli.py`.
  - Verification: `.venv/bin/pytest -v` (22/22 passed) and `.venv/bin/factory validate --task runs/pilot_click_task --out runs/pilot_validate_g3 --harbor-bin .venv/bin/harbor --with-mutation` (`valid=True`, `nop=0.0`, `oracle=1.0`, `G4_spec_alignment=pass`, `G6_hygiene=clean`, `G3_mutation=14/15 score=0.9333`).
- **Phase 3 automated generation pipeline (2026-11-29 21:07 IST):**
  - `c55e909` — `pipeline`: added `LLMConfig`/`OpenAIChatBackend`/`generate_structured` (`src/task_factory/llm/client.py`), `map_python_package` (`src/task_factory/map/mapper.py`), `propose_features` (`src/task_factory/propose/proposer.py`), fail-closed `check_novelty` & `select_diverse_proposals` (`src/task_factory/propose/guards.py`), and `author_task_spec_first`/`generate_diff_in_worktree` (`src/task_factory/author/author.py`).
  - `67c264d` — `cli`: wired `factory run` end-to-end across Stages 1–6 + `run_summary.json`. Proof: `src/task_factory/cli.py`.
  - Verification: `.venv/bin/pytest -v` (18/18 passed) and `map_python_package(Path('repos/click/src/click'))` (`modules: 17 symbols: 367`). Note: live LLM `factory run` not yet executed (depends on Ollama / API key).
- **Phase 2 validation harness (2026-11-29 20:57 IST):**
  - `1fac053` — `harness`: added `HarborTaskSpec`/`write_harbor_package`, `compute_reward`/`render_test_sh`, and `run_harbor_agent`/`parse_harbor_run_logs`/`validate_task_package`. Proof: `src/task_factory/harbor/package.py`, `src/task_factory/harbor/reward.py`, `src/task_factory/harness/runner.py`.
  - `d8e7acf` — `pipeline`: added `profile_repository` (3x pytest runner, flake quarantine, `pass_to_pass.json`). Proof: `src/task_factory/profile/profiler.py`.
  - `95cfda0` — `gates`: added `TaskEvidence`/`GateRecord`/`write_task_evidence`. Proof: `src/task_factory/report/evidence.py`.
  - `e21e874` — `cli`: added `factory validate --task ... --out ...`. Proof: `src/task_factory/cli.py`.
  - Verification: `.venv/bin/pytest -v` (9/9 passed) and `.venv/bin/factory validate --task runs/pilot_click_task --out runs/pilot_validate --harbor-bin .venv/bin/harbor` (`valid=True nop=0.0 oracle=1.0`, `runs/pilot_validate/evidence.json`).
- **Phase 1 pilot task (`runs/pilot_click_task/`, 2026-11-29 20:50 IST):** Built and validated `innodata/click-group-aliases` (`Group.add_command`/`@group.command`/`@group.group` `aliases`, help formatting, conflict `ValueError` validation; confirmed absent from `8.5.1` and `origin/main`).
  - `harbor run -p runs/pilot_click_task -a nop` → `0.0` (`F2P_PASSED=0 F2P_TOTAL=6 REWARD=0.0 REWARD_REASON=feature_partial_0_of_6`, all regressions passed).
  - `harbor run -p runs/pilot_click_task -a oracle` → `1.0` (`F2P_PASSED=6 F2P_TOTAL=6 REWARD=1.0 REWARD_REASON=all_feature_and_regression_passed`).
  - Findings codified in `e79e85b` (`.workflows/skills/harbor-task-packaging/SKILL.md`): `less` required in `click` Dockerfile for `test_echo_via_pager`; Harbor Docker provider rejects `network_mode = "no-network"`, so use `network_mode = "public"` with offline tests.
- **Phase 0 Harbor smoke test (2026-11-29 20:33 IST):** Docker `29.6.1` (`aarch64`, 10 CPUs, 8 GiB) verified online. Ran `harbor run -p runs/hello -a nop` (reward `0.0`, `verifier/test-stdout.txt` confirmed `FAILED ../tests/test_outputs.py::test_hello_file`) and `-a oracle` (reward `1.0`). Confirmed `environment_mode = "shared"` works in `harbor run` (note: `harbor lint` warns `[shared-verifier]` on `shared` mode).
- `e85d550` / `a499dfb` — `docs`: updated `README.md` with judge-friendly overview and User & Judge Flow Mermaid diagram. Proof: `README.md`.
- `76296b4` / `95ff34c` — `docs`: added teammate-facing `ARCHITECTURE.md` (with 4 Mermaid diagrams), moved Brief + Research + consolidated `NOTES.md` into gitignored `docs/`, and removed root `DECISIONS.md`, `OPEN_QUESTIONS.md`, `TECH_DOC.md`. Proof: `ARCHITECTURE.md`, `.gitignore`, `README.md`.
- `5cd960e` / `a492437` — `workflow`: initialized `.workflows/` system (`AGENTS.md`, `ANCHOR.md`, 7 subagents, 5 skills). Proof: `.workflows/AGENTS.md`, `.workflows/ANCHOR.md`.
- `64680a3` — `chore`: initialized Phase 0 skeleton (`pyproject.toml`, `.gitignore`, `src/task_factory/cli.py`, `tests/test_cli.py`), installed `harbor==0.25.0`, verified `pallets/click` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, tag `8.5.1`) 3/3 `pytest` runs (`2433 passed, 25 skipped, 31000 deselected, 1 xfailed`), pushed to private GitHub repo `santhoshkumar0918/innodata-coding-task-factory`.

## In progress right now

- **Phase 5 & Phase 6 (2026-12-03 18:26 IST — Docker `linux/x86_64` validation 5/5 green; Harbor Compose check pending `docker-compose`):**
  - Docker `29.9.0 x86_64` verified (`newgrp docker`). All 5 tasks in `runs/final_5/tasks/` passed 3x `nop` (`0.0`, `P2P_EXIT=0`), 3x `oracle` (`1.0`, `P2P_EXIT=0`), `G3_mutation` (`0.8667`, `0.80`, `0.80`, `1.0`, `1.0`), `G4_spec_alignment` (structural), and `G6_hygiene`.
  - Deliverables written: `runs/final_5/EVIDENCE_REPORT.md`, `runs/final_5/run_summary.json`, `runs/final_5/evidence/*.json`, `runs/final_5/docker_val/*`, and `README.md` updated.
  - Pipeline improvements: `src/task_factory/author/author.py`, `src/task_factory/llm/client.py`, `src/task_factory/gates/mutation.py`, `src/task_factory/cli.py`, `tests/test_pipeline_{author,llm}.py`, `.gitignore` (`.agents/` ignored).
  - **Remaining gap for `harbor run`:** `harbor run` requires `docker compose` (`sudo pacman -S docker-compose docker-buildx`).

## Next task

1. Install `docker-compose` + `docker-buildx` (`sudo pacman -S docker-compose docker-buildx`) and run `.venv/bin/factory validate --task "$t" --out "runs/final_5/full_val/$(basename "$t")" --harbor-bin "$(pwd)/.venv/bin/harbor" --with-mutation --with-flakiness` for all 5 tasks.
2. Record the end-to-end walkthrough demo video for Phase 6 submission.

## Durable facts

- **Target repository:** `pallets/click`, release tag `8.5.1`, peeled `base_commit` = `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (verified 3/3 green `pytest` runs from `repos/click`), license `BSD-3-Clause` (`repos/click/LICENSE.txt`).
- **Harbor CLI:** `harbor==0.25.0` installed in `.venv`. `harbor task init` generates `schema_version = "1.4"` (uses `network_mode = "public" | "none" | "allowlist"`, `[metadata]` allows arbitrary keys such as `base_commit`, and `[verifier]` supports `environment_mode = "shared" | "separate"`).
- **Local Python:** `.venv` uses CPython `3.13.18` (factory requires `>=3.11`).
- **Machine:** MacBook Air Apple Silicon `arm64`, 16 GiB RAM, 228 GiB free disk (reference runner for final validation is the Linux `x86_64` machine).
- **GitHub remote:** `https://github.com/santhoshkumar0918/innodata-coding-task-factory.git` (private, `main`).

## Resume checklist

```bash
git log --oneline -5
git status --short
.venv/bin/pytest
.venv/bin/harbor --version
docker info --format '{{.ServerVersion}}'
```
