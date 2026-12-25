"""``recitara script``: who says what, and what is heard around it."""

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from recitara.cli.options import JsonOption, ProjectArg, whole_line
from recitara.cli.session import Session, ShowGroup, session
from recitara.cli.tables import basis_text
from recitara.contract.editing.lines import needs_check
from recitara.domain.book import Chapter
from recitara.domain.cast import Cast
from recitara.domain.delivery import Delivery, Emotion, Loudness
from recitara.domain.script import Ambience, ChapterScript, Room, Scene, Segment, SoundCue

app = typer.Typer(
    cls=ShowGroup,
    no_args_is_help=True,
    help="Show who says what and how, correct it, and change the sounds around it.",
)

LineArg = Annotated[
    str,
    typer.Argument(
        metavar="LINE",
        help="Its id, as shown by `script show --ids` or `check`.",
        callback=whole_line,
    ),
]
WHO, SOUNDS = "Who speaks, and how", "What is heard around it"
"""The parts of ``recitara script --help``. ``lines`` and ``sounds`` add to them."""


@app.command(rich_help_panel=WHO)
def show(
    ctx: typer.Context,
    project: ProjectArg,
    chapter: Annotated[
        int | None, typer.Option(min=1, help="Which chapter, counted from 1.")
    ] = None,
    ids: Annotated[bool, typer.Option("--ids", help="Show the id of every line, too.")] = False,
    doubtful: Annotated[
        bool,
        typer.Option(
            "--doubtful",
            help="Only lines whose speaker is little more than a guess; without --chapter in the "
            "whole book.",
        ),
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """Print a chapter as a script: speakers, direction, scenes and sounds, with reasons."""
    run = session(ctx)
    if doubtful:
        _show_doubtful(run, project, chapter, as_json=as_json)
        return
    if chapter is None:
        raise typer.BadParameter("Say which chapter, for example --chapter 1.")
    script = run.studio.scripts.get(project, chapter - 1)
    if as_json:
        run.print_json(script)
        return
    page = run.studio.store.open(project).chapter(chapter - 1)
    print_script(run.out, page, script, run.studio.casts.get(project), ids=ids)


def _show_doubtful(run: Session, project: str, chapter: int | None, *, as_json: bool) -> None:
    folder = run.studio.store.open(project)
    pages = folder.book().chapters if chapter is None else (folder.chapter(chapter - 1),)
    cast = run.studio.casts.get(project)
    table = _grid()
    found: list[Segment] = []
    for page in pages:
        script = folder.script(page.index)
        for segment in filter(needs_check, script.segments if script else ()):
            found.append(segment)
            table.add_row(segment.id, name_of(cast, segment.speaker), text_of(page, segment))
    if as_json:
        run.print_json(found)
    elif found:
        run.out.print(table)
        run.note(
            f"\nRight as it is: recitara script confirm {project} LINE …\n"
            f"Somebody else says it: recitara script speaker {project} LINE WHO"
        )
    else:
        run.out.print("There is no doubt about who speaks.")


# --- On paper ------------------------------------------------------------------------------


def print_script(
    console: Console, page: Chapter, script: ChapterScript, cast: Cast, *, ids: bool = False
) -> None:
    """Print a chapter in reading order."""
    console.print(Text(f"{page.index + 1}. {page.title}", style="bold"))
    scenes = {scene.first_paragraph: scene for scene in script.scenes}
    cues = list(script.cues)
    table = _grid()
    for segment in script.segments:
        for start in [n for n in sorted(scenes) if n <= segment.paragraph]:
            if table.row_count:
                console.print(table)
                table = _grid()
            console.print()
            console.print(describe_scene(scenes.pop(start)))
        line = text_of(page, segment)
        speaker = Text(name_of(cast, segment.speaker), style="bold")
        table.add_row(
            speaker, direction(segment.delivery), f"{line}  [{segment.id}]" if ids else line
        )
        while cues and cues[0].at < segment.end:
            cue = cues.pop(0)
            sound = Text(f"~ {describe_sound(cue)}  [{cue.id}]  ").append(_why(cue))
            table.add_row("", "", sound)
    console.print(table)


def text_of(page: Chapter, segment: Segment) -> str:
    """Return the words of a line on one line."""
    return " ".join(page.slice(segment.start, segment.end).split())


def name_of(cast: Cast, speaker: str) -> str:
    """Return what the speaker of a line is called."""
    character = cast.get(speaker)
    return character.name if character else speaker


def _grid() -> Table:
    table = Table.grid(padding=(0, 2))
    table.add_column(max_width=20)
    table.add_column(max_width=18, style="dim")
    table.add_column()
    return table


def describe_scene(scene: Scene) -> Text:
    """Return where a scene takes place, and what is heard throughout it."""
    facts = [scene.setting, scene.mood, "" if scene.room is Room.NONE else scene.room.value]
    text = Text(f"Scene [{scene.id}]", style="bold")
    text.append("  " + (", ".join(f.replace("_", " ") for f in facts if f) or "no details"), "dim")
    for ambience in scene.ambience:
        text.append(f"\n  ~ {describe_sound(ambience)} throughout  ", "not bold").append(
            _why(ambience)
        )
    return text


def describe_sound(sound: SoundCue | Ambience) -> str:
    """Return a sound and, if somebody chose one, its level."""
    return sound.sound if sound.level is None else f"{sound.sound} at {sound.level:.0%}"


def _why(sound: SoundCue | Ambience) -> Text:
    quoted = "; ".join(f"“{e.quote}” ({e.source.file}:{e.source.line})" for e in sound.evidence)
    text = basis_text(sound.basis)
    return text.append(f" {quoted or sound.reason}".rstrip(), "dim")


def direction(delivery: Delivery) -> str:
    """Return how a line is said, or nothing if it is said plainly."""
    words = [
        "" if delivery.emotion is Emotion.NEUTRAL else delivery.emotion.value,
        "" if delivery.loudness is Loudness.NORMAL else delivery.loudness.value,
        *(state.value for state in delivery.vocalisations),
        "slowly" if delivery.pace <= 0.9 else "quickly" if delivery.pace >= 1.1 else "",
    ]
    return ", ".join(word for word in words if word)
