# Open Questions & Known Risks — Innodata Coding Task Factory (Track 1)

## Unresolved / Operational Items

1. **Free-tier LLM coding reliability (`nvidia/nemotron-3.5-super-vl-120b-a12b` vs `gemini-flash-lite-latest`):**
   - `gemini-flash-lite-latest` produced **5/5** validated Harbor tasks on `linux/x86_64` (`runs/final_5/` on the Linux reference runner, with documented minor manual fixes in `EVIDENCE_REPORT.md` Section 5).
   - Testing on macOS with `NVIDIA_API_KEY` (`nvidia/nemotron-3.5-super-vl-120b-a12b`) showed strong speed on small/medium prompts (2–7s), but lower pass rates on multi-file `pallets/click` authoring & oracle retries (`0/5` full `oracle=1.0` in automated macOS run, with partial passes up to `0.8333`).
2. **Harbor `network_mode` vs strict offline enforcement:**
   - Harbor `0.25.0` rejects `network_mode = "no-network"` in `task.toml`. `task.toml` therefore uses `network_mode = "public"`. Generated tests are not designed to use the network, but no gate currently enforces it (`G6_hygiene` checks leakage and Dockerfile hygiene, not network use). Candidate fix: run the verifier with `pytest-socket --disable-socket`.
3. **Host-path sensitivity in `pallets/click` (`test_expand_args`):**
   - Running `pytest repos/click/tests` from the factory repo root fails 1 test (`test_expand_args`) due to relative `tests/conftest.py` path expectations; running inside `repos/click` or inside Docker `/app` passes cleanly.
4. **Demo video deliverable:**
   - End-to-end walkthrough demo video for Phase 6 submission still needs to be recorded by the team.
