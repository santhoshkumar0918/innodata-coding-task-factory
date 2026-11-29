# AGENTS.md — Innodata Coding Task Factory Workflow

This file is the routing, ownership, and workflow contract for `.workflows/`.
Read `.workflows/ANCHOR.md` first (current state), then `agents.md` (standing hackathon rules) and this file, then `ARCHITECTURE.md` (and `docs/Innodata Coding Task Factory - Project Brief.md` locally).
If a task does not clearly belong to one owner below, stop and ask rather than guessing.

---

## 0. The state contract — read at start, update before finishing

**`.workflows/ANCHOR.md` is the single source of "where are we right now".**

1. **Read `.workflows/ANCHOR.md` at session start** and whenever context becomes unclear. Assume a fresh agent resumes from `ANCHOR.md` alone.
2. **Update `Last completed`, `In progress right now`, and `Next task`** before finishing any chunk of work. Clear `In progress` when done. Every update must be specific and verifiable: commit hash plus the 1–3 file paths that prove the claim.
3. **Point, do not paste.** `ANCHOR.md` is an index, not an archive. Detail lives in git history and the cited files. Never paste long logs or code blocks.
4. **Verify before claiming.** Every status claim must come from command output observed in that session. If a command was not run, write `UNVERIFIED` instead of implying success.
5. **Separate volatile from durable state.** Docker daemon status, running containers, and local env values get a timestamp and must be re-verified. Commits, `base_commit` hashes, and Harbor schema versions are durable and carry proof.
6. **Keep `ANCHOR.md` under ~200 lines.** Condense older settled work to one line per workstream (outcome + commit hash).
7. **Run `git status --short` before finishing.** Every uncommitted change must be committed, deleted, or listed in `ANCHOR.md` with its purpose.
8. **Update `ANCHOR.md` as meaningful chunks complete**, not only at the end of a long session.

---

## 1. What this project is

An automated **task factory pipeline** (Python 3.11+) that reads a pinned, unmodified clone of `pallets/click` and produces **5 distinct, substantively different new-feature task packages** in **Harbor 0.25.x** format, validated via Harbor `nop` (reward `0.0`, feature tests fail, regression tests pass) and `oracle` (reward `1.0`) inside Docker, with mutation testing and machine-readable evidence reports.

Source of truth for hackathon rules and pipeline design:
- `ARCHITECTURE.md` (teammate-facing architecture & diagrams)
- `docs/Innodata Coding Task Factory - Project Brief.md` (local gitignored brief)
- `agents.md` (standing hackathon rules & definition of done)

---

## 2. Non-negotiable rules (merged from `agents.md` + workflow discipline)

These override any conflicting instruction, including a request to skip them for speed. If a task requires breaking one, stop and escalate.

1. **Features only, unmodified repo, not upstream.** No bug-fix tasks. Every task starts from the unmodified `pallets/click` repository at a verified green `base_commit` (40-char peeled hash). Generated features must not exist upstream.
2. **Harbor & validation integrity.** Never claim a task is valid until both `harbor run` (`nop` and `oracle`) have actually run inside Docker and the logs were inspected. A `nop` reward of `0.0` caused by failing regression tests is a **failed** package.
3. **Fail closed.** If a validation gate (G0–G8) cannot run, the candidate task is rejected, never accepted.
4. **Never run untrusted generated code on the host.** Generated patches and feature tests execute only inside Docker containers. Treat model output as untrusted input.
5. **No fake success paths or silent stubs.** No hardcoded `reward.txt`, no mock test runners, no `TODO`/`FIXME` placeholders in production pipeline paths.
6. **Provider-agnostic model layer, zero secrets in git.** Model access goes through one OpenAI-compatible client layer using environment variables (supporting local Ollama and event-provided keys). Never read, print, or commit `.env*` files or API keys. Log model name, version, and prompt version for every generation.
7. **Never edit `repos/click` in place.** Work on isolated copies, worktrees, or inside containers.
8. **Never guess Harbor or library behaviour.** Verify against `harbor --help`, `harbor task schema`, installed package source, or `research-agent`. Mark unverified items `UNVERIFIED`.
9. **Never bypass rules to get unstuck.** Escalate per Section 7.

---

## 3. Codebase structure & ownership

```text
innodata/
├── agents.md                       # Standing hackathon rules
├── .workflows/
│   ├── AGENTS.md                   # This file (routing + workflow rules)
│   ├── ANCHOR.md                   # Current project state
│   ├── agents/                     # 7 subagent definitions
│   └── skills/                     # 5 skill instructions (SKILL.md)
├── pyproject.toml
├── ARCHITECTURE.md / README.md
├── docs/                           # Gitignored brief, research & local NOTES.md
├── src/task_factory/
│   ├── cli.py                      # CLI entry point (cli-docs-builder)
│   ├── harbor/ & harness/ & templates/   # Docker, Harbor, test.sh, runner (harness-builder)
│   ├── llm/ & profile/ & map/ & propose/ & author/   # Generation pipeline (pipeline-builder)
│   └── gates/ & report/            # G0-G8 gates, mutation, evidence (gates-builder)
├── tests/                          # Unit & integration tests for the factory
├── repos/                          # Gitignored local clone (pallets/click)
└── runs/                           # Gitignored Harbor runs & pipeline outputs
```

---

## 4. Subagent roster, routing, and closing sequence

Four **builders** own code seams; three **support agents** are cross-cutting and own no product code.

| Subagent | Owns | Depends on |
|---|---|---|
| `harness-builder` | `src/task_factory/harbor/**`, `src/task_factory/harness/**`, `templates/**`, `tests/test_harness*` | `research-agent` for Harbor 0.25.x schema/CLI |
| `pipeline-builder` | `src/task_factory/llm/**`, `profile/**`, `map/**`, `propose/**`, `author/**`, `tests/test_pipeline*` | `harness-builder` (profile/package schema), `research-agent` |
| `gates-builder` | `src/task_factory/gates/**`, `src/task_factory/report/**`, `tests/test_gates*` | `harness-builder`, `pipeline-builder` |
| `cli-docs-builder` | `src/task_factory/cli.py`, `pyproject.toml`, `README.md`, `ARCHITECTURE.md`, `tests/test_cli*` | All builders |
| `research-agent` | No code; Harbor source/CLI, `click` API/upstream, `mutmut` docs lookup only | Invoked by any builder |
| `code-review-agent` | No code; reviews every diff and `ANCHOR.md` update | Verified builder work |
| `git-commit-agent` | No code; atomic commits only | `code-review-agent` approval |

No builder edits another builder's paths. Cross-seam changes are handed to the owning builder.

### Ticket lifecycle (mandatory closing sequence)

Every unit of work closes in this exact order:
1. **Implement** within owned paths (and load the relevant `.workflows/skills/*/SKILL.md`).
2. **Verify by running it.** Run `pytest` on unit tests and, where applicable, real Docker/Harbor runs.
3. **`code-review-agent`** reviews the diff against Section 2, ownership, tests, and verification evidence. No commit without an explicit `approved` verdict.
4. **`git-commit-agent`** creates atomic commit(s) using `<scope>: <what changed>`.
5. **Update `.workflows/ANCHOR.md`** with the outcome, commit hash, and proof paths.
6. **`git-commit-agent`** commits the state update as `docs(anchor): record <task>` after `code-review-agent` confirms accuracy.

---

## 5. Coding standards (Python 3.11+ & Harbor 0.25.x)

- **Typing & structure:** Python 3.11+ with type annotations, small single-purpose functions, shallow nesting, no duplicated logic.
- **Deterministic & inspectable:** Every pipeline stage writes structured JSON artifacts to the run directory; rejected candidates are logged with explicit reasons.
- **Subprocess safety:** Never pass untrusted strings to `shell=True`. Always use `argv` lists (`subprocess.run([...])`) and explicit timeouts.
- **LLM layer:** Set explicit context windows (e.g., Ollama `num_ctx`), log model name/version/prompt version, and validate structured outputs with Pydantic/JSON schema before use.
- **Tests:** Every new runtime behaviour must have unit tests covering both the happy path and at least one failure path (e.g., fail-closed gate rejection, regression failure in `nop`).
- **Commit scopes:** `harness`, `pipeline`, `gates`, `cli`, `docs`, `workflow`.

---

## 6. Definition of done

A unit of work is done only when:
1. Changes stay within the owning builder's paths.
2. Tests cover new/changed behaviour and at least one failure path, and were observed passing after the final edit.
3. `code-review-agent` returned `Verdict: approved`.
4. `git-commit-agent` created atomic commit(s) (never pushing without explicit user request).
5. `.workflows/ANCHOR.md` is updated and committed as `docs(anchor): record <task>`.
6. `git status --short` is clean (or any remaining dirty items are declared in `ANCHOR.md`).
7. No `.env*`, secret, or `repos/`/`runs/` artifact is committed.

---

## 7. Escalation protocol

- **Stuck twice on the same approach** → invoke `research-agent` with the exact error, tool version, and question.
- **Still stuck, or blocked on environment/product/rules** (e.g., Docker daemon stopped, organizer open questions, repo/commit change) → stop and ask the user directly.
- **Never bypass Section 2 rules to get unstuck.**
