"""The part of ``recitara cast`` about who somebody is and what happens to their voice."""

from collections.abc import Callable
from typing import Annotated

import typer

from recitara.cli.cast import SOUND, WHOLE, app
from recitara.cli.following import telling_what_follows
from recitara.cli.options import JsonOption, ProjectArg
from recitara.cli.session import Session, session
from recitara.contract.editing.characters import Change, lock, rename, reuse, who_is
from recitara.contract.errors import NotFoundError
from recitara.domain.cast import NARRATOR_ID, Character, CharacterRole

WhoArg = Annotated[
    str, typer.Argument(metavar="WHO", help="Their name, or the id that `cast show` prints.")
]
_PARTS = [role.value for role in CharacterRole if role is not CharacterRole.NARRATOR]


StretchOption = Annotated[
    int | None,
    typer.Option(
        "--stretch",
        min=1,
        help="A later part of the book, by its number in `cast show`. Without: the usual voice.",
    ),
]


def stretch_index(character: Character, stretch: int | None) -> int | None:
    """Return the position in ``phases`` of a stretch that is named by its number."""
    if stretch is not None and stretch > len(character.phases):
        raise NotFoundError(
            f"The voice of {character.name} has no stretch {stretch}. See: recitara cast show"
        )
    return None if stretch is None else stretch - 1


def change(run: Session, project: str, who: str, recipe: Change) -> tuple[Character, Character]:
    """Change somebody, unless they were changed elsewhere in between. Return before and after."""
    cast = run.client.cast(project)
    before = who_is(cast.value, who)
    after = run.client.replace_character(project, recipe(before), based_on=cast.version).value
    return before, after


def _tell(
    ctx: typer.Context,
    project: str,
    who: str,
    recipe: Change,
    words: Callable[[Character], str],
    *,
    as_json: bool,
) -> None:
    run = session(ctx)
    with telling_what_follows(run, project, quiet=as_json):
        _, after = change(run, project, who, recipe)
        if as_json:
            run.print_json(after)
        else:
            run.out.print(words(after))


@app.command("lock", rich_help_panel=SOUND)
def lock_voice(
    ctx: typer.Context, project: ProjectArg, who: WhoArg, as_json: JsonOption = False
) -> None:
    """Keep a voice as it is, whatever the description says or another reading finds."""
    _tell(
        ctx,
        project,
        who,
        lock(True),
        lambda c: f"The voice of {c.name} is locked. Nobody but you changes it.",
        as_json=as_json,
    )


@app.command("unlock", rich_help_panel=SOUND)
def unlock_voice(
    ctx: typer.Context, project: ProjectArg, who: WhoArg, as_json: JsonOption = False
) -> None:
    """Let a voice follow its description again."""
    _tell(
        ctx,
        project,
        who,
        lock(False),
        lambda c: f"The voice of {c.name} is not locked any more.",
        as_json=as_json,
    )


@app.command("reuse", rich_help_panel=SOUND)
def reuse_voice(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    wanted: Annotated[
        bool, typer.Option("--yes/--no", help="Take the voice along, or find a new one there.")
    ] = True,
    as_json: JsonOption = False,
) -> None:
    """Decide whether somebody keeps their voice in the next book of the series."""

    def words(character: Character) -> str:
        if character.reuse_voice:
            return f"{character.name} will have the same voice in the next book."
        return f"{character.name} will get a new voice in the next book."

    _tell(ctx, project, who, reuse(wanted), words, as_json=as_json)


@app.command("rename", rich_help_panel=WHOLE)
def rename_character(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    name: Annotated[str | None, typer.Option(help="What they are called.")] = None,
    also: Annotated[
        list[str] | None,
        typer.Option(
            help='Another name for them; may be repeated. Replaces those known; "" for none.'
        ),
    ] = None,
    part: Annotated[
        CharacterRole | None,
        typer.Option(
            metavar=f"[{'|'.join(_PARTS)}]",
            help="How large their part is. The larger ones choose their voices first.",
        ),
    ] = None,
    as_json: JsonOption = False,
) -> None:
    """Correct somebody's name, their other names, or the size of their part."""
    if name is None and also is None and part is None:
        raise typer.BadParameter("Say what to change: --name, --also or --part.")
    if part is CharacterRole.NARRATOR:
        raise typer.BadParameter(
            "Who tells the story is chosen with: recitara cast teller", param_hint="--part"
        )

    def recipe(before: Character) -> Character:
        others = before.aliases if also is None else also
        return rename(name or before.name, "\n".join(others), part or before.role)(before)

    def words(character: Character) -> str:
        others = f", also {', '.join(character.aliases)}" if character.aliases else ""
        return f"{character.name}{others}: {character.role.value} part."

    _tell(ctx, project, who, recipe, words, as_json=as_json)


@app.command(rich_help_panel=WHOLE)
def merge(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    same_as: Annotated[
        str, typer.Argument(metavar="SAME_AS", help="Who they really are. This entry stays.")
    ],
    as_json: JsonOption = False,
) -> None:
    """Say that two characters are the same person. WHO goes, and SAME_AS says all the lines.

    The name of the one that goes is kept as another name. This cannot be undone.
    """
    run = session(ctx)
    cast = run.client.cast(project).value
    absorbed, kept = who_is(cast, who), who_is(cast, same_as)
    with telling_what_follows(run, project, quiet=as_json):
        merged = run.client.merge_characters(project, keep=kept.id, absorb=absorbed.id)
        if as_json:
            run.print_json(merged)
            return
        now = merged.get(kept.id) or kept
        run.out.print(
            f"{absorbed.name} and {kept.name} are one person now, with {now.line_count} lines."
        )


@app.command(rich_help_panel=WHOLE)
def teller(
    ctx: typer.Context,
    project: ProjectArg,
    who: Annotated[
        str,
        typer.Argument(
            metavar="WHO", help=f"Who says “I”; `{NARRATOR_ID}` gives the story a voice of its own."
        ),
    ],
    as_json: JsonOption = False,
) -> None:
    """Choose which character tells the story. The narration is then read in their voice."""
    run = session(ctx)
    cast = run.client.cast(project)
    character = who_is(cast.value, who)
    itself = character.id == NARRATOR_ID
    wanted = cast.value.model_copy(update={"narrator_is": None if itself else character.id})
    told = "The story is told in a voice of its own now."
    if not itself:
        told = f"{character.name} tells the story now."
    with telling_what_follows(run, project, quiet=as_json):
        changed = run.client.replace_cast(project, wanted, based_on=cast.version).value
        if as_json:
            run.print_json(changed)
        else:
            run.out.print(told)
