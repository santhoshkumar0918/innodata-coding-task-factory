# Manual Interventions Log

## `runs/submission_5/` (Work Order 2 Run — Final)

- **Manual task edits:** **None** (`0` manual edits to any file under `runs/submission_5/tasks/*`, `instruction.md`, `tests/test_feature.py`, or `solution/solve.sh`).
- Every generation step, automatic oracle patch repair, bucket fallback, and uncovered-bucket refill executed strictly through `factory run` (`--resume`) using `gemini-flash-lite-latest` with 2-key rotation in `.env`.
- Honest validation outcome across all gates (`G1`–`G8c`):
  - **5/5** tasks passed automated Stage 6 (`G1_nop=0.0`, `G2_oracle=1.0`, `G7_behavioral=PASS`), **5/5** passed `G5_flakiness` (`3x` consistent), **5/5** passed `G6_hygiene` (`clean`), and **5/5** passed `harbor lint` with zero schema errors (only the documented `[shared-verifier]` notice).
  - Real LLM `G4_spec_alignment` passed **2/5** (`command-alias-resolution`, `context-parameter-source-chaining`) and strictly flagged **3/5** (`default-map-file-loader`, `file-permission-mode-validation`, `table-output-formatter`) for minor spec/test coverage gaps without any human patching.
  - Upgraded 7-operator AST `G3_mutation` passed **2/5** at `>= 0.70` (`default-map-file-loader`: `80%`, `table-output-formatter`: `73.3%`) and scored `66.7%`, `60.0%`, `33.3%` on the remaining 3, logging exact surviving mutants in `runs/submission_5/REPORT.md`.

## Historical Reference (`runs/final_5/`)

- Untouched and preserved intact as historical evidence (`5/5` passed Harbor validation with 5 documented fixes detailed in `runs/final_5/EVIDENCE_REPORT.md` Section 5 and `TECH_DOC.md` Section 6A).
