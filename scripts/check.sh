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
  uv run "$@" pytest -q -m "not models and not network"
}

if [ $# -eq 0 ]; then
  run
else
  for version in "$@"; do
    echo "== Python $version"
    UV_PROJECT_ENVIRONMENT=".venv-$version" run --python "$version"
  done
fi

if [ -f web/package.json ]; then
  (cd web && { [ -d node_modules ] || npm ci; } && npm run check && npm run build)
fi
