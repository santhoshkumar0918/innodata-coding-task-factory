#!/usr/bin/env bash
# Assemble the Hugging Face Space (live terminal dashboard) build folder from a finished run.
#
# Usage: scripts/build-space.sh <run_dir> [out_dir]        (default out_dir: build/space)
#
# Copies only what the dashboard reads (evidence, task packages, summaries). It deliberately leaves out
# llm_cache/ (raw prompts and responses) and refuses to continue if anything looks like a credential.
set -euo pipefail

RUN="${1:?usage: scripts/build-space.sh <run_dir> [out_dir]}"
OUT="${2:-build/space}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

[ -f "$RUN/run_summary.json" ] || { echo "error: $RUN has no run_summary.json (is it a finished factory run?)" >&2; exit 1; }

rm -rf "$OUT"
mkdir -p "$OUT/demo_run"

cp "$ROOT/deploy/space/Dockerfile" "$ROOT/deploy/space/start.sh" "$ROOT/deploy/space/README.md" "$OUT/"
cp "$ROOT/pyproject.toml" "$ROOT/requirements.lock" "$OUT/"
cp -r "$ROOT/src" "$OUT/src"
find "$OUT/src" -name "__pycache__" -type d -prune -exec rm -rf {} +

for f in run_summary.json proposals.json selected_proposals.json rejected_candidates.json repo_map.json novelty_corpus.json; do
  [ -f "$RUN/$f" ] && cp "$RUN/$f" "$OUT/demo_run/$f"
done
[ -f "$RUN/profile/pass_to_pass.json" ] && mkdir -p "$OUT/demo_run/profile" && cp "$RUN/profile/pass_to_pass.json" "$OUT/demo_run/profile/"
[ -d "$RUN/evidence" ] && cp -r "$RUN/evidence" "$OUT/demo_run/evidence"
if [ -d "$RUN/tasks" ]; then
  # Task packages without their environment/ and any logs: the dashboard shows spec, patch, tests and gates.
  mkdir -p "$OUT/demo_run/tasks"
  for t in "$RUN"/tasks/*/; do
    n="$(basename "$t")"
    mkdir -p "$OUT/demo_run/tasks/$n"
    for part in instruction.md task.toml solution tests; do
      [ -e "$t$part" ] && cp -r "$t$part" "$OUT/demo_run/tasks/$n/$part"
    done
  done
fi

if grep -rIEl '(sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{20,}|hf_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY|api[_-]?key["'"'"' :=]+[A-Za-z0-9_-]{20,})' "$OUT/demo_run" >/dev/null; then
  echo "error: something that looks like a credential is in the run data; inspect before publishing:" >&2
  grep -rIEl '(sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{20,}|hf_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY|api[_-]?key["'"'"' :=]+[A-Za-z0-9_-]{20,})' "$OUT/demo_run" >&2
  rm -rf "$OUT"
  exit 1
fi

du -sh "$OUT" | sed 's/^/built: /'
echo "Space folder ready: $OUT"
echo "Test locally:  docker build -t task-factory-viewer $OUT && docker run --rm -p 7860:7860 task-factory-viewer   ->  http://localhost:7860"
echo "Deploy:        push the contents of $OUT to a Hugging Face Space (SDK: Docker). See README."
