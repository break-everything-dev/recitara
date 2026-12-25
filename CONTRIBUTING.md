# Contributing

```bash
uv sync --all-extras        # Python side
uv run pytest -n auto       # fast tests, no models, no network; one process per processor
uv run pytest -m models     # needs speech models; slow
uv run ruff format . && uv run ruff check . && uv run mypy && uv run lint-imports
uv run python scripts/qml.py --fix   # QML: format and check
```

All of the above must pass. CI runs everything except the `models` and `network` tests.

## House rules

- **Read `docs/architecture.md` first**, and `docs/window.md` for the window. The layering is
  enforced; if you need to break it, the design needs a conversation, not an exception.
- **Domain values are immutable.** Use `model_copy(update=...)`.
- **Never let generated text near the reading.** See decision 1.
- **Say where it came from.** New inferred data needs a `Basis` and a reason.
- **Errors are for people.** Raise a `RecitaraError` subclass with a sentence that says what
  happened and what to do. Never swallow an exception silently.
- **Tests describe behaviour**, in names that read as sentences. No test may need a
  network, a key or a model unless it is marked.
- **Comments explain why.** The code should already say what.
- Public functions have docstrings and full types. British spelling, in code and prose.
- Commit messages: imperative subject under 72 characters, body for the why.
- Pull requests are merged with a merge commit that carries their description, so that the reasons
  stay with the code wherever it goes. `main` is only ever added to: a mistake is corrected with
  a new commit, never by rewriting.
- What users notice goes into `CHANGELOG.md`, under *Unreleased*.
- What runs in CI is pinned: actions to a commit, with the version beside it, packages by `uv.lock`.
  Dependabot proposes newer ones once a month.
- No personal data, host names, local paths or keys in code, tests, docs or commits.
