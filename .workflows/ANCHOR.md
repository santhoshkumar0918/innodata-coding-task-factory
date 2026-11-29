# ANCHOR — Current Project State

> This file is state, not rules. Workflow rules and routing live in `.workflows/AGENTS.md` and `agents.md`.
> Update this file as meaningful chunks complete so a fresh agent can resume from it alone.

**Last updated:** 2026-11-29 20:23 IST — Added `ARCHITECTURE.md` with Mermaid diagrams (`95ff34c`), moved brief/research + consolidated `NOTES.md` into gitignored `docs/`, and removed root `DECISIONS.md`/`OPEN_QUESTIONS.md`/`TECH_DOC.md`. Docker daemon on Mac is still not running, blocking the final Phase 0 `harbor run` (`nop`/`oracle`) smoke test.

## Read this first

1. `.workflows/ANCHOR.md` — this state file.
2. `.workflows/AGENTS.md` — workflow routing, ownership, closing sequence.
3. `agents.md` — standing hackathon rules & definition of done.
4. `ARCHITECTURE.md` — teammate-facing architecture, Mermaid diagrams, and solution overview.
5. `docs/` (gitignored locally) — `Innodata Coding Task Factory - Project Brief.md`, `Innodata coding task factory research.md`, and `NOTES.md`.

Then run `git log --oneline -5` and `git status --short` before trusting any claim.

## Last completed

- `a499dfb` — `docs`: updated `README.md` with a judge-friendly overview, User & Judge Flow Mermaid diagram, Quick Start commands, Harbor `0.25.x` package layout, and declared tools. Proof: `README.md`.
- `95ff34c` — `docs`: added teammate-facing `ARCHITECTURE.md` (simple + detailed explanations and 4 Mermaid diagrams), moved Brief + Research + consolidated `NOTES.md` into gitignored `docs/`, and removed root `DECISIONS.md`, `OPEN_QUESTIONS.md`, `TECH_DOC.md`. Proof: `ARCHITECTURE.md`, `.gitignore`, `README.md`.
- `a492437` — `workflow`: initialized `.workflows/` system (`AGENTS.md`, `ANCHOR.md`, 7 subagent definitions in `.workflows/agents/`, 5 skills in `.workflows/skills/`) merging `agents.md` hackathon rules with the implement -> verify -> review -> commit -> ANCHOR lifecycle. Proof: `.workflows/AGENTS.md`, `.workflows/ANCHOR.md`.
- `64680a3` — `chore`: initialized Phase 0 project skeleton (`pyproject.toml`, `.gitignore`, `src/task_factory/cli.py`, `tests/test_cli.py`), docs (`README.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md`, `TECH_DOC.md`), installed `harbor==0.25.0` in `.venv`, verified `pallets/click` at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (tag `8.5.1`) passes `pytest` 3/3 times (`2433 passed, 25 skipped, 31000 deselected, 1 xfailed`), and scaffolded `runs/hello/` via `harbor task init`. Pushed to private GitHub repo `santhoshkumar0918/innodata-coding-task-factory` (`main`). Proof: `pyproject.toml`, `src/task_factory/cli.py`, `tests/test_cli.py`.

## In progress right now

- **Phase 0 Harbor smoke test (`runs/hello/`):** `runs/hello/` is scaffolded (`harbor task init`), but `harbor run -p runs/hello -a nop` and `-a oracle` are **BLOCKED** because Docker Desktop / OrbStack is not running on this Mac (`/Users/santhoshkumar0918/.docker/run/docker.sock` missing as of 2026-11-29 14:10 IST).

## Next task

1. **Finish Phase 0 (requires user to start Docker Desktop/OrbStack):**
   - Run `harbor run -p runs/hello -a nop -k 1 -o runs/hello_out --no-delete -y` and `-a oracle`.
   - Inspect container mounts (`/tests`, `/logs/verifier/reward.txt`) and confirm `environment_mode = "shared"` vs `"separate"` in Harbor `0.25.0`.
2. **Phase 1 (first hand-built `click` task):**
   - Hand-build 1 complete new-feature task package for `pallets/click` in `runs/pilot_click_task/` using `environment_mode = "shared"`, `fail_to_pass.json`, `pass_to_pass.json`, `solve.sh`, and `test.sh`.
   - Validate `nop` = `0.0` (feature tests fail, regressions pass) and `oracle` = `1.0`.
3. **Phase 2 (validation harness):**
   - Implement `harness-builder` modules: profile stage, Harbor package writer, `test.sh` reward calculator, `nop`/`oracle` runner with log inspection, and JSON evidence report.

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
