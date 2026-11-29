---
name: harbor-task-packaging
description: Rules and schema for building valid Harbor 0.25.x task packages for pallets/click. Use when generating or validating task directories, task.toml, Dockerfiles, solve.sh, or test.sh.
---

# Harbor 0.25.x Task Packaging

## 1. Required 5-part package layout
```text
<task-name>/
├── instruction.md          # ONLY file visible to the evaluated agent
├── task.toml               # schema_version = "1.4"
├── environment/
│   └── Dockerfile          # Pinned Python base + bash + unmodified click at base_commit
├── solution/
│   └── solve.sh            # Applies reference patch (git apply)
└── tests/
    ├── test.sh             # Runs pytest on fail_to_pass + pass_to_pass, writes reward.txt
    ├── fail_to_pass.json   # List of new feature test nodeids
    └── pass_to_pass.json   # List of existing regression test nodeids
```

## 2. `task.toml` (verified against `harbor==0.25.0` schema)
- `schema_version = "1.4"`
- `[task]` (`name`, `version`, `description`, `keywords`, `[[task.authors]]`)
- `[metadata]` (`additionalProperties = true`): store `base_commit` (40-char peeled SHA `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), `repository = "https://github.com/pallets/click"`, `license = "BSD-3-Clause"`.
- `[verifier]`: `environment_mode = "shared"` (so verifier tests the agent's modified `/app`), `timeout_sec = 600.0`. (Note: Harbor `0.25.0`'s `DockerEnvironment` rejects `network_mode = "no-network"` with `ValueError`; keep `network_mode = "public"` in `[environment]` and omit override in `[verifier]` for Docker runs, while ensuring tests themselves never make network calls.)
- `[environment]`: `build_timeout_sec = 600.0`, `network_mode = "public"`, `os = "linux"`.

## 3. `environment/Dockerfile` hygiene
- Pin base image (e.g. `python:3.13-slim`), ensure `bash`, `git`, and `less` (required by `click`'s `test_echo_via_pager` regression tests) are installed.
- Clone or copy `pallets/click` at the exact `base_commit`, install `-e .` + `pytest`, and **strip future git objects/tags** (shallow single-commit clone or `rm -rf .git` if not needed by `solve.sh`) so agents cannot mine upstream history.
- **NEVER `COPY` `tests/` or `solution/` into `environment/Dockerfile`.**

## 4. `tests/test.sh` reward computation
Per Brief Section 4:
1. Run `pass_to_pass` regression tests and `fail_to_pass` feature tests deterministically (`pytest -p no:cacheprovider`).
2. **If ANY regression test fails → write `0.0` to `/logs/verifier/reward.txt`.**
3. **If ALL feature tests pass (and all regressions pass) → write `1.0`.**
4. **Otherwise → write `passed_feature / total_feature` (0.0 to <1.0).**
5. Never leave `/logs/verifier/reward.txt` unwritten on test failure (only crash = null reward).

## 5. Validation commands
- `harbor lint <task_dir>`
- `harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y` → reward `0.0` **because feature tests fail**, with regression tests passing.
- `harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y` → reward `1.0`.
