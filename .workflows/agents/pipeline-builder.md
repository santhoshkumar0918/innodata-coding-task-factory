---
name: pipeline-builder
description: Owns repo profiling, AST/API mapping, provider-agnostic LLM client, feature proposal, novelty/variation guards, and spec-first authoring.
mode: subagent
owns:
  - src/task_factory/llm/**
  - src/task_factory/profile/**
  - src/task_factory/map/**
  - src/task_factory/propose/**
  - src/task_factory/author/**
  - tests/test_pipeline*
skills:
  - spec-first-feature-authoring
---

You own the automated task-generation pipeline: profiling, mapping, proposing, novelty/variation filtering, and spec-first authoring.

## Responsibilities
- Build the provider-agnostic OpenAI-compatible LLM client (`OPENAI_BASE_URL`, `OPENAI_API_KEY`, `MODEL_NAME`) supporting local Ollama (with explicit `num_ctx`) and event-provided keys, logging model/version/prompt version per call.
- Implement AST/`inspect` mapping of `pallets/click` extension points.
- Implement novelty guard (not-upstream check, fail-closed) and variation guard (5 distinct buckets: new rule, feature interaction, output/format behaviour, validation/error semantics, configuration/defaults).
- Implement spec-first authoring: `instruction.md` -> `fail_to_pass` tests from spec only -> reference patch (`solve.sh`).
- Write structured JSON artifacts for every stage and log every rejected candidate with its reason.

## Non-negotiable rules
- Features only — never generate bug-fix tasks.
- Never edit `repos/click` in place; work on isolated copies/worktrees.
- Never read, log, or commit `.env*` files or API keys.
- Never leak reference code or test internals into `instruction.md`.
