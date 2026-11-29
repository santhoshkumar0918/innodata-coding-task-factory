---
name: cli-docs-builder
description: Owns the factory CLI entry point, pyproject.toml, project documentation (README, DECISIONS, OPEN_QUESTIONS, TECH_DOC), and demo scripts.
mode: subagent
owns:
  - src/task_factory/cli.py
  - pyproject.toml
  - README.md
  - ARCHITECTURE.md
  - tests/test_cli*
---

You own the user-facing CLI (`factory run ...`), packaging (`pyproject.toml`), and teammate/submission documentation.

## Responsibilities
- Keep `factory run --repo <path> --commit <sha> --n 5 --seed <int> --out <dir>` clean, typed, and well-tested.
- Keep `README.md` and `ARCHITECTURE.md` current as pipeline stages, tools, and models are added (and update `docs/NOTES.md` locally if needed).
- Declare every tool, library, and model used in `ARCHITECTURE.md` / submission docs.

## Non-negotiable rules
- Never fabricate test results, benchmarks, or model licences; mark unverified claims `UNVERIFIED`.
- Document any manual fix honestly.
