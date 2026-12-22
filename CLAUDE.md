# For coding agents

Read `CONTRIBUTING.md` and `docs/architecture.md` before changing anything. In short:
layering is enforced by `lint-imports`, domain values are immutable, text to be spoken is
always sliced from `Chapter.text`, and every inferred value says why.

Before you commit: `uv run ruff format . && uv run ruff check . && uv run mypy &&
uv run lint-imports && uv run pytest`.
