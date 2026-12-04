#!/usr/bin/env bash
set -euo pipefail

# Offline reproducible demo: replays cached LLM outputs with zero API calls or API keys.
CACHE_DIR="${1:-runs/submission_5/llm_cache}"
OUT_DIR="${2:-runs/demo_replay}"
REPO_DIR="${3:-repos/click}"
COMMIT="${4:-cf19179e8e2fd54c601378cec9e0d21bb12b6fb1}"

if [ ! -f "${CACHE_DIR}/manifest.json" ]; then
  echo "Cache not found at ${CACHE_DIR}. Pass a valid llm_cache directory as argument 1." >&2
  exit 1
fi

rm -rf "${OUT_DIR}"
.venv/bin/factory run \
  --repo "${REPO_DIR}" \
  --commit "${COMMIT}" \
  --n 5 \
  --replay "${CACHE_DIR}" \
  --out "${OUT_DIR}" \
  --pytest-bin "$(pwd)/repos/.click-venv/bin/pytest" \
  --harbor-bin "$(pwd)/.venv/bin/harbor"

.venv/bin/factory report --out "${OUT_DIR}"
echo "Demo complete! Report -> ${OUT_DIR}/REPORT.md"
