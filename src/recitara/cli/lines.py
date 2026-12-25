"""The part of ``recitara script`` about single lines: who says them, and how."""

from pathlib import Path
from typing import Annotated

import typer

from recitara.cli.following import telling_what_follows
from recitara.cli.options import JsonOption, ProjectArg, chapter_of
from recitara.cli.script import WHO, LineArg, app, direction, name_of, text_of
from recitara.cli.session import Session, session
from recitara.contract.editing.characters import who_is
from recitara.contract.wording.format import count
from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.script import Segment

LinesArg = Annotated[
    list[str], typer.Argument(metavar="LINE…", help="Ids, as shown by `script show --ids`.")
]


@app.command(rich_help_panel=WHO)
def speaker(
    ctx: typer.Context,
    project: ProjectArg,
    line: LineArg,
    who: Annotated[
        str,
        typer.Argument(
            metavar="WHO", help="Their name or id. For somebody new: `cast add --line`."
        ),
    ],
    as_json: JsonOption = False,
) -> None:
    """Give a line to somebody else."""
    run = session(ctx)
    cast = run.studio.casts.get(project)
    # Both can speak without being in the cast.
    character = who if who in {NARRATOR_ID, UNKNOWN_ID} else who_is(cast, who).id
    with telling_what_follows(run, project, quiet=as_json):
        changed = run.studio.scripts.update_segment(
            project, chapter_of(line), line, speaker=character
        ).part
        _tell(run, project, changed, as_json=as_json)


@app.command(rich_help_panel=WHO)
def confirm(ctx: typer.Context, project: ProjectArg, lines: LinesArg) -> None:
    """Say that lines of which the reading was not sure are with the right speaker.

    `script show PROJECT --doubtful` lists them. Nothing has to be recorded again.
    """
    from recitara.project.scripts import require_segment

    run = session(ctx)
    for line in lines:
        chapter = chapter_of(line)
        known = require_segment(run.studio.scripts.get(project, chapter), line)
        run.studio.scripts.update_segment(project, chapter, line, speaker=known.speaker)
    left = sum(chapter.lines_to_check for chapter in run.studio.details.chapters(project))
    more = f" {count(left, 'line')} left to look at." if left else " There is no doubt left."
    run.out.print(f"Confirmed {count(len(lines), 'line')}.{more}")


@app.command(rich_help_panel=WHO)
def direct(
    ctx: typer.Context,
    project: ProjectArg,
    line: LineArg,
    mood: Annotated[Emotion | None, typer.Option(help="In which mood it is said.")] = None,
    strength: Annotated[
        float | None, typer.Option(min=0, max=100, help="How strong the mood is, in per cent.")
    ] = None,
    loudness: Annotated[Loudness | None, typer.Option(help="How loud.")] = None,
    pace: Annotated[
        float | None,
        typer.Option(min=0.6, max=1.6, help="How quick, 1 is as they usually speak."),
    ] = None,
    state: Annotated[
        list[str] | None,
        typer.Option(
            help=f"What else is to be heard: {', '.join(Vocalisation)}. May be repeated; "
            'replaces what there is, "" for nothing.'
        ),
    ] = None,
    note: Annotated[
        str | None,
        typer.Option(help="A direction in your words, for engines that understand them."),
    ] = None,
    plain: Annotated[
        bool, typer.Option("--plain", help="First take back every direction there is.")
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """Change how a line is said: its mood, loudness and pace. The words never change."""
    from recitara.project.scripts import require_segment

    chosen = {
        "emotion": mood,
        "intensity": None if strength is None else strength / 100,
        "loudness": loudness,
        "pace": pace,
        "vocalisations": None if state is None else _states(state),
        "note": None if note is None else note.strip(),
    }
    changes = {name: value for name, value in chosen.items() if value is not None}
    if not changes and not plain:
        raise typer.BadParameter("Say what to change, for example --mood sad.")
    run = session(ctx)
    chapter = chapter_of(line)
    segment = require_segment(run.studio.scripts.get(project, chapter), line)
    before = Delivery() if plain else segment.delivery
    with telling_what_follows(run, project, quiet=as_json):
        changed = run.studio.scripts.update_segment(
            project, chapter, line, delivery=before.model_copy(update=changes)
        ).part
        _tell(run, project, changed, as_json=as_json)


@app.command(rich_help_panel=WHO)
def hear(
    ctx: typer.Context,
    project: ProjectArg,
    line: LineArg,
    out: Annotated[Path | None, typer.Option(help="Where to write it. Default: LINE.wav")] = None,
) -> None:
    """Write a file with a line as it will sound in the chapter, without background."""
    run = session(ctx)
    recording = run.client.preview(project, chapter_of(line), line)
    file = out or Path(f"{line}.wav")
    file.write_bytes(recording)
    run.out.print(str(file), soft_wrap=True)


def _states(words: list[str]) -> tuple[Vocalisation, ...]:
    wanted = [word.strip().lower() for word in words if word.strip()]
    if not set(wanted) <= set(Vocalisation):
        raise typer.BadParameter(f"Known are: {', '.join(Vocalisation)}.", param_hint="--state")
    return tuple(Vocalisation(word) for word in dict.fromkeys(wanted))


def _tell(run: Session, project: str, segment: Segment, *, as_json: bool) -> None:
    if as_json:
        run.print_json(segment)
        return
    page = run.studio.store.open(project).chapter(chapter_of(segment.id))
    who = name_of(run.studio.casts.get(project), segment.speaker)
    how = f" ({said})" if (said := direction(segment.delivery)) else ""
    run.out.print(f"{who}{how}: {text_of(page, segment)}")
