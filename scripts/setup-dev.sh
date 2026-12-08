#!/usr/bin/env bash
# One-shot developer/judge setup, used by the devcontainer (GitHub Codespaces) and usable locally:
# creates .venv with the pinned dependencies, then prepares the click clone and its test venv.
set -euo pipefail

python3 -m venv .venv
.venv/bin/pip install --quiet --disable-pip-version-check -r requirements.lock
.venv/bin/pip install --quiet --disable-pip-version-check --no-deps -e .
bash scripts/setup-click.sh

echo
echo "Ready. Activate with: source .venv/bin/activate"
echo "Then: factory --help   |   factory tui --out runs/<run>   |   ./scripts/demo.sh"
