"""The part of ``recitara cast`` about voices that change in the course of the book."""

from typing import Annotated

import typer

from recitara.cli.cast import LATER, app
from recitara.cli.following import telling_what_follows
from recitara.cli.options import JsonOption, ProjectArg, chapter_of
from recitara.cli.people import WhoArg, change, stretch_index
from recitara.cli.session import Session, session
from recitara.contract.editing.characters import add_phase, change_phase, remove_phase
from recitara.contract.editing.phases import glide_note, later_phase
from recitara.domain.cast import Character, VoicePhase

StretchArg = Annotated[
    int, typer.Argument(metavar="STRETCH", min=1, help="Its number in `cast show`.")
]
ChapterOption = Annotated[
    int | None, typer.Option("--chapter", min=1, help="It begins with this chapter.")
]
LineOption = Annotated[
    str, typer.Option("--line", help="Or at this line, by its id in `script show --ids`.")
]


@app.command("add-stretch", rich_help_panel=LATER)
def add_stretch(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    chapter: ChapterOption = None,
    line: LineOption = "",
    name: Annotated[str, typer.Option(help="What to call it, e.g. “Years later”.")] = "",
    glide: Annotated[
        bool, typer.Option(help="Get there little by little, or change at once.")
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """Let a voice change from some place on: somebody grows up, or falls ill.

    It sounds as before until you say how: recitara cast voice BOOK WHO --stretch N
    """
    run = session(ctx)
    place = _place(run, project, chapter, line)
    chapters = run.studio.details.chapters(project)
    given = {**place, "glide": glide, **({"label": name} if name else {})}
    added: list[VoicePhase] = []

    def recipe(character: Character) -> Character:
        added.append(later_phase(character, chapters).model_copy(update=given))
        return add_phase(added[-1])(character)

    _, after = change(run, project, who, recipe)
    if as_json:
        run.print_json(after)
        return
    number = _number(after, added[-1])
    _tell(run, project, after, number)
    run.note(
        "It sounds as before until you change that: "
        f"recitara cast voice {project} {after.id} --stretch {number} --age 60"
    )


@app.command("change-stretch", rich_help_panel=LATER)
def change_stretch(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    stretch: StretchArg,
    chapter: ChapterOption = None,
    line: LineOption = "",
    name: Annotated[str, typer.Option(help="What to call it.")] = "",
    glide: Annotated[
        bool | None, typer.Option(help="Get there little by little, or change at once.")
    ] = None,
    as_json: JsonOption = False,
) -> None:
    """Give a stretch another name, let it begin somewhere else, or glide into it."""
    run = session(ctx)
    changes = _place(run, project, chapter, line)
    changes |= {"label": name} if name else {}
    changes |= {"glide": glide} if glide is not None else {}
    if not changes:
        raise typer.BadParameter("Say what to change: --chapter, --line, --name or --glide.")
    moved: list[VoicePhase] = []

    def recipe(character: Character) -> Character:
        index = stretch_index(character, stretch) or 0
        moved.append(character.phases[index].model_copy(update=changes))
        return change_phase(index, **changes)(character)

    with telling_what_follows(run, project, quiet=as_json):
        _, after = change(run, project, who, recipe)
        if as_json:
            run.print_json(after)
        else:  # It may have overtaken others, and has another number then.
            _tell(run, project, after, _number(after, moved[-1]))


@app.command("remove-stretch", rich_help_panel=LATER)
def remove_stretch(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    stretch: StretchArg,
    as_json: JsonOption = False,
) -> None:
    """Let the voice go on as it was before this stretch."""
    run = session(ctx)
    with telling_what_follows(run, project, quiet=as_json):
        before, after = change(
            run, project, who, lambda c: remove_phase(stretch_index(c, stretch) or 0)(c)
        )
        if as_json:
            run.print_json(after)
            return
        gone = before.phases[stretch - 1].label
        run.out.print(f"“{gone}” is gone; the voice of {after.name} goes on as before.")


def _place(run: Session, project: str, chapter: int | None, line: str) -> dict[str, object]:
    """Return where a stretch begins, if that was said."""
    if line:
        from recitara.project.scripts import require_segment

        index = chapter_of(line)
        segment = require_segment(run.studio.scripts.get(project, index), line)
        return {"chapter": index, "paragraph": segment.paragraph}
    if chapter is not None:
        run.studio.store.open(project).chapter(chapter - 1)  # Raises if there is none.
        return {"chapter": chapter - 1, "paragraph": 0}
    return {}


def _number(character: Character, phase: VoicePhase) -> int:
    """Return the number of a stretch, wherever the order of the book has put it."""
    known = [(p.chapter, p.paragraph, p.label) for p in character.phases]
    return known.index((phase.chapter, phase.paragraph, phase.label)) + 1


def _tell(run: Session, project: str, character: Character, number: int) -> None:
    phase = character.phases[number - 1]
    how = "gets there little by little" if phase.glide else "changes at once"
    run.out.print(
        f"Stretch {number}, “{phase.label}”, begins with chapter {phase.chapter + 1}, paragraph "
        f"{phase.paragraph + 1}. The voice of {character.name} {how}.",
        soft_wrap=True,
    )
    engine = run.studio.details.get(project).engine
    infos = (entry.info for entry in run.studio.services.engines())
    info = next((info for info in infos if info.id == engine), None)
    if note := glide_note(info, phase) if info else "":
        run.note(note)
