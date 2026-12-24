#!/usr/bin/env bash
# Everything CI runs, locally. Usage: scripts/check.sh [python-version ...]
# With versions, each gets a throwaway environment; without, the current one is used.
set -euo pipefail
cd "$(dirname "$0")/.."

run() {
  uv run "$@" ruff format --check .
  uv run "$@" ruff check .
  uv run "$@" mypy
  uv run "$@" lint-imports
  uv run "$@" python scripts/qml.py
  uv run "$@" pytest -q -n auto --dist worksteal -m "not models and not network"
}

if [ $# -eq 0 ]; then
  run
else
  for version in "$@"; do
    echo "== Python $version"
    UV_PROJECT_ENVIRONMENT=".venv-$version" run --python "$version"
  done
fi
