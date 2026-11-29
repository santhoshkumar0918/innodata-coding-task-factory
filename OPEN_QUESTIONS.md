# Open Questions

Copied from `Innodata Coding Task Factory - Project Brief.md` (Section 12) in priority order, plus new questions discovered during setup.

1. **Deadlines:** idea-deck due date, final submission deadline, timezone.
2. **Models:** what API access, subscriptions or credits do organizers provide, and with what limits? May the pipeline call hosted models during judging, or must it run offline or with judges' keys?
3. **Reward computation:** does Harbor or our `test.sh` compute the reward from `fail_to_pass.json` and `pass_to_pass.json`? Is there a sample task or validator? *(Check during Phase 0 Harbor inspection.)*
4. **`task.toml` schema:** exact fields for `base_commit`, repository details and licensing. *(Check `harbor task init` / Harbor 0.25.x source during Phase 0.)*
5. **Judging weights:** the guide lists three criteria without weights. Which is authoritative?
6. **Judge environment:** CPU architecture, Docker resources, time limits, whether network is available at generation time (the pipeline may need to clone upstream for the novelty check).
7. **Variation:** does "5 distinct tasks" mean 5 packages from a single run of the pipeline? Are example tasks provided?
8. **Team size and roles:** 3 or 4 people? Confirm.
9. **Hardware:** specs of the TUF F15 (RAM, GPU/VRAM) and the Macs (chip, RAM), which decide what local models are practical. *(Current MacBook Air verified: Apple Silicon arm64, 16 GiB RAM, 228 GiB free disk.)*
10. **Licence:** confirm click's licence (`BSD-3-Clause`, verify from repo `LICENSE.txt`) and that derived task packages may be shared.

