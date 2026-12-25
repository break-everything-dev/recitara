"""The tables of settings and environment variables in the manual match the program."""

import ast
import re
from collections.abc import Iterator
from functools import cache
from pathlib import Path

import pytest

import recitara
from recitara.contract.keys import KEY_VARIABLES
from recitara.contract.services import NO_MODEL, Preferences
from recitara.contract.settings import list_settings
from recitara.domain.base import Model
from recitara.domain.settings import ProductionSettings
from recitara.llm import list_providers

_MANUAL = Path(__file__).parents[2] / "docs" / "cli.md"


def rows(heading: str) -> list[str]:
    """Return the rows of the tables below a heading."""
    section = _MANUAL.read_text("utf-8").split(f"\n### {heading}\n")[1].split("\n#")[0]
    return [line for line in section.splitlines() if line.startswith("| `")]


@pytest.mark.parametrize(
    ("heading", "model"),
    [("The settings of a book", ProductionSettings), ("Defaults", Preferences)],
)
def test_the_manual_says_of_every_setting_what_the_program_says(
    heading: str, model: type[Model]
) -> None:
    said = [
        f"| `{s.name}` | {s.about.replace('* * *', '`* * *`')} | {s.accepts} |"
        for s in list_settings(model(), model())
    ]
    listed = [row for row in rows(heading) if not row.startswith("| `recitara")]
    assert listed == said, "The table in docs/cli.md should be:\n" + "\n".join(said)


@pytest.mark.parametrize("model", [ProductionSettings, Preferences])
def test_every_setting_is_explained_in_a_sentence(model: type[Model]) -> None:
    for setting in list_settings(model(), model()):
        assert setting.about.endswith("."), setting.name
        assert setting.accepts, setting.name


def test_the_providers_named_for_the_default_are_those_there_are() -> None:
    named = next(s for s in list_settings(Preferences(), Preferences()) if s.name == "llm_provider")
    assert set(re.split(r", | or ", named.accepts)) == {NO_MODEL, *(p.id for p in list_providers())}


def test_the_manual_lists_every_environment_variable_there_is() -> None:
    documented = {row.split("`")[1] for row in rows("Environment variables")}
    ours = {name for name in KEY_VARIABLES if name.startswith("RECITARA_")}
    assert documented == looked_at() | (KEY_VARIABLES - ours)


# --- What the code looks at ---------------------------------------------------------------


@cache
def _files() -> tuple[ast.Module, ...]:
    folder = Path(recitara.__file__).parent
    return tuple(ast.parse(file.read_text("utf-8")) for file in sorted(folder.rglob("*.py")))


def looked_at() -> set[str]:
    """Find the environment variables that the code asks for by name."""
    names = _constants()
    found: set[str] = set()
    for tree in _files():
        # `for name in NAMES` stands for each of them.
        loops = [n for n in ast.walk(tree) if isinstance(n, ast.comprehension | ast.For)]
        looping = {ast.unparse(loop.target): _words(loop.iter, names) for loop in loops}
        for asked in _questions(tree):
            found |= _words(asked, names) or looping.get(ast.unparse(asked), set())
    return found


def _constants() -> dict[str, set[str]]:
    """Return the names that stand for a text, or for several, anywhere in the code."""
    return {
        target.id: words
        for tree in _files()
        for node in tree.body
        if isinstance(node, ast.Assign) and (words := _words(node.value, {}))
        for target in node.targets
        if isinstance(target, ast.Name)
    }


def _words(node: ast.expr, names: dict[str, set[str]]) -> set[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return {node.value}
    if isinstance(node, ast.Tuple):
        return {word for part in node.elts for word in _words(part, names)}
    return names.get(node.id, set()) if isinstance(node, ast.Name) else set()


def _questions(tree: ast.Module) -> Iterator[ast.expr]:
    """Yield what is asked for in ``environ.get(…)``, ``environ[…]`` and the like."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
            if "environ" in ast.unparse(node.value):
                yield node.slice
        elif isinstance(node, ast.Call) and node.args:
            called = ast.unparse(node.func)
            if called.endswith("getenv") or re.search(r"environ(ment\(\))?\.get$", called):
                yield node.args[0]
