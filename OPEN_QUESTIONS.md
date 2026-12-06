# Open Questions & Known Risks — Innodata Coding Task Factory (Track 1)

## Unresolved / Operational Items

1. **Free-tier LLM coding reliability (`nvidia/nemotron-3.5-super-vl-120b-a12b` vs `gemini-flash-lite-latest`):**
   - `gemini-flash-lite-latest` produced **5/5** validated Harbor tasks on `linux/x86_64` (`runs/final_5/` on the Linux reference runner, with documented minor manual fixes in `EVIDENCE_REPORT.md` Section 5).
   - Testing on macOS with `NVIDIA_API_KEY` (`nvidia/nemotron-3.5-super-vl-120b-a12b`) showed strong speed on small/medium prompts (2–7s), but lower pass rates on multi-file `pallets/click` authoring & oracle retries (`0/5` full `oracle=1.0` in automated macOS run, with partial passes up to `0.8333`).
2. **Harbor `network_mode` vs strict offline enforcement:**
   - Harbor `0.25.0` rejects `network_mode = "no-network"` in `task.toml`, so packages declare `network_mode = "public"`. Mitigated via pre-installed dependencies in `environment/Dockerfile` and a static `G6_hygiene` ban on network API imports/calls (`requests`, `httpx`, `aiohttp`, `urllib.request`, `http.client`, `socket`) verified by unit tests. Network isolation via Docker flags would still require upstream Harbor support.
3. **Host-path sensitivity in `pallets/click` (`test_expand_args`):**
   - Running `pytest repos/click/tests` from the factory repo root fails 1 test (`test_expand_args`) due to relative `tests/conftest.py` path expectations; running inside `repos/click` or inside Docker `/app` passes cleanly.
4. **Demo video deliverable:**
   - End-to-end walkthrough demo video for Phase 6 submission still needs to be recorded by the team.
5. **Replay sensitivity to repair-loop runtime timings (`runs/submission_5`):**
   - `factory run --replay runs/submission_5/llm_cache` hit `ReplayMiss` (exit 2) at patch-repair `retry 2/2` of `env-prefix-override` because Docker `pytest` elapsed timing (e.g. `in 8.43s`) inside `verifier/test-stdout.txt` changed the prompt SHA-256 hash between runs. `_extract_failure_excerpt` in `author/author.py` now normalizes volatile `in \d+\.\d+s` and `pytest-of-*` strings for future recordings.
