"""``recitara settings``: every choice about a book, by its name."""

from typing import Annotated

import typer
from pydantic import JsonValue

from recitara.cli import tables
from recitara.cli.options import JsonOption, ProjectArg, SetOption, chosen_settings
from recitara.cli.session import Session, session
from recitara.contract.consequences import to_do_again
from recitara.contract.errors import InvalidChangeError
from recitara.contract.projects import ProjectDetail
from recitara.contract.requests import ProjectPatch
from recitara.contract.settings import (
    Setting,
    as_change,
    book_defaults,
    in_words,
    list_settings,
    names_meant,
    understand,
    value_of,
)
from recitara.domain.settings import ProductionSettings


def settings(
    ctx: typer.Context,
    project: ProjectArg,
    name: Annotated[
        str | None, typer.Argument(help="Which one, e.g. pauses.sentence. Without: all of them.")
    ] = None,
    value: Annotated[
        str | None, typer.Argument(help="What it is to be. Without: say what it is now.")
    ] = None,
    put: SetOption = None,
    reset: Annotated[
        list[str] | None,
        typer.Option(
            metavar="NAME",
            help="Put a setting back to its default, or a group such as pauses. Repeatable.",
        ),
    ] = None,
    as_json: JsonOption = False,
) -> None:
    """Show the settings of a book with what they do, or change them.

    Afterwards you are told which chapters no longer fit. Nothing is recorded before you ask
    for it. The defaults for new books are in `recitara config`.
    """
    if name is not None and name.startswith("-"):
        raise typer.BadParameter(f"There is no option {name}.")
    run = session(ctx)
    before = run.studio.details.get(project)
    changes = _changes(run, before, name, value, put or [], reset or [])
    after = before
    if changes:
        patch = ProjectPatch.model_validate({"settings": as_change(changes)})
        after = run.client.update_project(project, patch)
    listed = _list(run, after)
    if name is not None or changes:
        asked = {*(_named(name) if name is not None else ()), *changes}
        listed = tuple(setting for setting in listed if setting.name in asked)
    if as_json:
        run.print_json(listed)
    elif not changes:
        run.out.print(tables.settings(listed))
        if name is None:
            run.note(f"\nChange one with: recitara settings {project} NAME VALUE")
    else:
        moved = [s for s in listed if s.value != value_of(before.settings, s.name)]
        for setting in moved:
            old = value_of(before.settings, setting.name)
            run.out.print(f"{setting.name} is {_shown(setting.value)} now. It was {_shown(old)}.")
        if not moved:
            run.out.print("Nothing to change: that is how it is already.")
        tell_what_follows(run, before, after, list(changes))
    run.warn([after.obstacle] if after.obstacle else [])


def tell_what_follows(
    run: Session, before: ProjectDetail, after: ProjectDetail, names: list[str]
) -> None:
    """Say what a change of settings has put out of date."""
    follows = to_do_again(before.stages, after.stages, names)
    if follows:
        # With an obstacle in the way, the note about it says what comes first.
        then = "" if after.obstacle else f" Next: recitara make {after.id}"
        run.out.print(f"{follows}{then}", soft_wrap=True)


def _list(run: Session, book: ProjectDetail) -> tuple[Setting, ...]:
    return list_settings(book.settings, _defaults(run, book))


def _defaults(run: Session, book: ProjectDetail) -> ProductionSettings:
    return book_defaults(book.metadata, run.studio.services.config())


def _changes(
    run: Session,
    book: ProjectDetail,
    name: str | None,
    value: str | None,
    put: list[str],
    reset: list[str],
) -> dict[str, JsonValue]:
    """Collect what is to change, by the names of the settings."""
    changes: dict[str, JsonValue] = {}
    defaults = _defaults(run, book)
    if "language" in reset:
        raise typer.BadParameter(
            "The language is that of the book, so there is no usual one. Set it by its name, e.g.: "
            f"recitara settings {book.id} language en"
        )
    for group in reset:
        changes |= {one: value_of(defaults, one) for one in _named(group)}
    changes |= chosen_settings(put)
    if name is not None and value is not None:
        try:
            changes[name] = understand(ProductionSettings, name, value)
        except InvalidChangeError as error:
            raise typer.BadParameter(str(error)) from error
    return changes


def _named(name: str) -> tuple[str, ...]:
    try:
        return names_meant(ProductionSettings, name)
    except InvalidChangeError as error:
        raise typer.BadParameter(str(error)) from error


def _shown(value: JsonValue) -> str:
    return in_words(value) or "empty"
