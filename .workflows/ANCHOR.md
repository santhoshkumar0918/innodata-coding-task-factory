# ANCHOR — Current Project State

> This file is state, not rules. Workflow rules and routing live in `.workflows/AGENTS.md` and `agents.md`.
> Update this file as meaningful chunks complete so a fresh agent can resume from it alone.

**Last updated:** 2026-11-29 20:33 IST — **Phase 0 COMPLETE.** Docker `29.6.1` (`aarch64`) verified online; `harbor run` on `runs/hello/` passed both `nop` (reward `0.0`, `test_hello_file` failed as expected) and `oracle` (reward `1.0`). Ready for Phase 1 (one hand-built `pallets/click` feature task).

## Read this first

1. `.workflows/ANCHOR.md` — this state file.
2. `.workflows/AGENTS.md` — workflow routing, ownership, closing sequence.
3. `agents.md` — standing hackathon rules & definition of done.
4. `ARCHITECTURE.md` — teammate-facing architecture, Mermaid diagrams, and solution overview.
5. `docs/` (gitignored locally) — `Innodata Coding Task Factory - Project Brief.md`, `Innodata coding task factory research.md`, and `NOTES.md`.

Then run `git log --oneline -5` and `git status --short` before trusting any claim.

## Last completed

- **Phase 0 Harbor smoke test (2026-11-29 20:33 IST):** Docker `29.6.1` (`aarch64`, 10 CPUs, 8 GiB) verified online. Ran `harbor run -p runs/hello -a nop` (reward `0.0`, `verifier/test-stdout.txt` confirmed `FAILED ../tests/test_outputs.py::test_hello_file`) and `-a oracle` (reward `1.0`). Confirmed `environment_mode = "shared"` works in `harbor run` (note: `harbor lint` warns `[shared-verifier]` on `shared` mode).
- `e85d550` / `a499dfb` — `docs`: updated `README.md` with judge-friendly overview and User & Judge Flow Mermaid diagram. Proof: `README.md`.
- `76296b4` / `95ff34c` — `docs`: added teammate-facing `ARCHITECTURE.md` (with 4 Mermaid diagrams), moved Brief + Research + consolidated `NOTES.md` into gitignored `docs/`, and removed root `DECISIONS.md`, `OPEN_QUESTIONS.md`, `TECH_DOC.md`. Proof: `ARCHITECTURE.md`, `.gitignore`, `README.md`.
- `5cd960e` / `a492437` — `workflow`: initialized `.workflows/` system (`AGENTS.md`, `ANCHOR.md`, 7 subagents, 5 skills). Proof: `.workflows/AGENTS.md`, `.workflows/ANCHOR.md`.
- `64680a3` — `chore`: initialized Phase 0 skeleton (`pyproject.toml`, `.gitignore`, `src/task_factory/cli.py`, `tests/test_cli.py`), installed `harbor==0.25.0`, verified `pallets/click` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, tag `8.5.1`) 3/3 `pytest` runs (`2433 passed, 25 skipped, 31000 deselected, 1 xfailed`), pushed to private GitHub repo `santhoshkumar0918/innodata-coding-task-factory`.

## In progress right now

- None (Phase 0 complete; ready to start Phase 1).

## Next task

1. **Phase 1 (first hand-built `click` task):**
   - Hand-build 1 complete new-feature task package for `pallets/click` in `runs/pilot_click_task/` using `environment_mode = "shared"`, `network_mode = "none"`, `fail_to_pass.json`, `pass_to_pass.json`, `solve.sh`, and `test.sh` (implementing the Brief's exact reward formula).
   - Validate `nop` = `0.0` (feature tests fail, all 2433 regression tests pass) and `oracle` = `1.0` (all feature + regression tests pass).
2. **Phase 2 (validation harness):**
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
