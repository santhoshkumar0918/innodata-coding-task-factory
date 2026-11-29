# Decisions Log

| Date | Decision | Reason | Alternatives | What Would Change It |
|---|---|---|---|---|
| 2026-11-29 | Target repository: `pallets/click` at release `8.5.1` (candidate peeled commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) | Pure Python (identical on arm64/x86_64), fast `pytest` loop, mature mutation testing (`mutmut`) | `colinhacks/zod` (needs pnpm build), `open-source-parsers/jsoncpp` (needs C++ build) | Baseline test suite fails or is flaky at this commit |
| 2026-11-29 | Pipeline language: Python 3.11+ with `src/task_factory` layout and stdlib `argparse` CLI | Minimal dependencies, matches `pallets/click` ecosystem, easy to run in standardized Docker | Typer/Click CLI | Need for complex subcommand UX later |
| 2026-11-29 | Provider-agnostic LLM client layer via OpenAI-compatible env vars (`OPENAI_BASE_URL`, `OPENAI_API_KEY`, `MODEL_NAME`) | Supports both local Ollama and organizer-provided API keys without code changes or secret commits | Provider-specific SDKs | Organizer requires a non-OpenAI-compatible SDK |
