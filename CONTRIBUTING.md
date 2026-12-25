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
- **Whatever we fetch is pinned** (see below), so that nobody else decides what runs on the computers
  of our users.
- No personal data, host names, local paths or keys in code, tests, docs or commits.

## What is pinned, and how it is renewed

| What | Where | To renew it |
|---|---|---|
| Our own packages | `uv.lock` | Dependabot proposes it once a month; or `uv lock --upgrade` |
| Actions of CI | the commit in each `uses:` line, with the version beside it | Dependabot, once a month |
| Packages of the engines with an environment of their own | `src/recitara/tts/worker/lists/<engine>`: `pyproject.toml` names the versions we tested, `uv.lock` every package with its digest | change the versions, run `uv lock` in that folder, install the engine with `recitara engines install` and let it read a page (`uv run pytest -m models`) |
| `uv` itself, for people who do not have it | `src/recitara/tts/worker/lists/uv.txt` | `echo "uv==VERSION" \| uv pip compile - --universal --generate-hashes -o …/uv.txt` |
| Voices and models | the revision in the address and the SHA-256, in the engine's module or its guest script | take the newest revision of the repository, download, listen, write down the digests |

An engine whose list changes is installed anew on the computers of those who have it, which can mean
gigabytes. Do it for a reason.
