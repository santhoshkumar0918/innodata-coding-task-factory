#!/usr/bin/env bash
# Prepare the target repository for the factory:
#   1. clone pallets/click (with its `origin`, needed by the G7 upstream-novelty check),
#   2. check out the pinned commit (the baseline the tasks are built on),
#   3. create a venv with click installed editable plus pytest; pass its pytest to `factory run`
#      with --pytest-bin (scripts/demo.sh expects it at repos/.click-venv/bin/pytest).
#
# Usage: scripts/setup-click.sh [clone_dir]      (default: repos/click)
set -euo pipefail

COMMIT="${CLICK_COMMIT:-cf19179e8e2fd54c601378cec9e0d21bb12b6fb1}"
DIR="${1:-repos/click}"
VENV="$(dirname "$DIR")/.click-venv"

mkdir -p "$(dirname "$DIR")"
if [ ! -d "$DIR/.git" ]; then
  git clone https://github.com/pallets/click "$DIR"
fi
git -C "$DIR" fetch --quiet origin
git -C "$DIR" checkout --quiet --detach "$COMMIT"

python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --disable-pip-version-check -e "$DIR" pytest

echo "click @ $(git -C "$DIR" rev-parse --short HEAD) ready in $DIR"
echo "pytest for --pytest-bin: $VENV/bin/pytest"
