"""``recitara script``: who says what, and what is heard around it."""

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from recitara.cli.options import JsonOption, ProjectArg, chapter_of
from recitara.cli.session import ShowGroup, session
from recitara.cli.tables import basis_text
from recitara.domain.book import Chapter
from recitara.domain.cast import Cast
from recitara.domain.delivery import Delivery, Emotion, Loudness
from recitara.domain.script import Ambience, ChapterScript, Room, Scene, SoundCue

app = typer.Typer(
    cls=ShowGroup, no_args_is_help=True, help="Show the script, and correct its sounds."
)

LevelOption = Annotated[
    float | None,
    typer.Option(min=0, max=100, help="Loudness in per cent of the voice. Default: the usual."),
]


@app.command()
def show(
    ctx: typer.Context,
    project: ProjectArg,
    chapter: Annotated[int, typer.Option(min=1, help="Which chapter, counted from 1.")],
    ids: Annotated[bool, typer.Option("--ids", help="Show the id of every line, too.")] = False,
    as_json: JsonOption = False,
) -> None:
    """Print a chapter as a script: speakers, direction, scenes and sounds, with reasons."""
    run = session(ctx)
    script = run.studio.scripts.get(project, chapter - 1)
    if as_json:
        run.print_json(script)
        return
    page = run.studio.store.open(project).chapter(chapter - 1)
    print_script(run.out, page, script, run.studio.casts.get(project), ids=ids)


@app.command("remove-sound")
def remove_sound(
    ctx: typer.Context,
    project: ProjectArg,
    sound: Annotated[str, typer.Argument(help="Its id, as shown by `script show`.")],
) -> None:
    """Take a sound out for good; a new analysis does not bring it back."""
    run = session(ctx)
    run.studio.sounds.remove_cue(project, chapter_of(sound), sound)
    run.out.print(f"Removed {sound}. Next: recitara render {project}")


@app.command("change-sound")
def change_sound(
    ctx: typer.Context,
    project: ProjectArg,
    sound: Annotated[str, typer.Argument(help="Its id, as shown by `script show`.")],
    to: Annotated[str, typer.Option(help="Another sound, in plain words.")] = "",
    level: LevelOption = None,
) -> None:
    """Replace a sound, or make it louder or softer."""
    changes: dict[str, object] = {"sound": to} if to else {}
    if level is not None:
        changes["level"] = level / 100
    if not changes:
        raise typer.BadParameter("Say what to change: --to or --level.")
    run = session(ctx)
    cue = run.studio.sounds.update_cue(project, chapter_of(sound), sound, changes).part
    run.out.print(f"{cue.id} is now {_sound(cue)}. Next: recitara render {project}")


@app.command("scene")
def change_scene(
    ctx: typer.Context,
    project: ProjectArg,
    scene: Annotated[str, typer.Argument(help="Its id, as shown by `script show`.")],
    background: Annotated[
        list[str] | None, typer.Option(help="What is heard throughout; may be repeated.")
    ] = None,
    silent: Annotated[bool, typer.Option("--silent", help="No background at all.")] = False,
    level: LevelOption = None,
    room: Annotated[Room | None, typer.Option(help="The space the voices are in.")] = None,
) -> None:
    """Change the background or the room of a scene."""
    changes: dict[str, object] = {"room": room} if room is not None else {}
    if background or silent:
        loudness = None if level is None else level / 100
        changes["ambience"] = [{"sound": b, "level": loudness} for b in background or ()]
    if not changes:
        raise typer.BadParameter("Say what to change: --background, --silent or --room.")
    run = session(ctx)
    changed = run.studio.sounds.update_scene(project, chapter_of(scene), scene, changes).part
    run.out.print(_scene(changed))
    run.out.print(f"Next: recitara render {project}")


# --- On paper ------------------------------------------------------------------------------


def print_script(
    console: Console, page: Chapter, script: ChapterScript, cast: Cast, *, ids: bool = False
) -> None:
    """Print a chapter in reading order."""
    names = {character.id: character.name for character in cast.characters}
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
            console.print(_scene(scenes.pop(start)))
        line = " ".join(page.slice(segment.start, segment.end).split())
        speaker = Text(names.get(segment.speaker, segment.speaker), style="bold")
        table.add_row(
            speaker, _direction(segment.delivery), f"{line}  [{segment.id}]" if ids else line
        )
        while cues and cues[0].at < segment.end:
            cue = cues.pop(0)
            sound = Text(f"~ {_sound(cue)}  [{cue.id}]  ").append(_why(cue))
            table.add_row("", "", sound)
    console.print(table)


def _grid() -> Table:
    table = Table.grid(padding=(0, 2))
    table.add_column(max_width=20)
    table.add_column(max_width=18, style="dim")
    table.add_column()
    return table


def _scene(scene: Scene) -> Text:
    facts = [scene.setting, scene.mood, "" if scene.room is Room.NONE else scene.room.value]
    text = Text(f"Scene [{scene.id}]", style="bold")
    text.append("  " + (", ".join(f.replace("_", " ") for f in facts if f) or "no details"), "dim")
    for ambience in scene.ambience:
        text.append(f"\n  ~ {_sound(ambience)} throughout  ", "not bold").append(_why(ambience))
    return text


def _sound(sound: SoundCue | Ambience) -> str:
    return sound.sound if sound.level is None else f"{sound.sound} at {sound.level:.0%}"


def _why(sound: SoundCue | Ambience) -> Text:
    quoted = "; ".join(f"“{e.quote}” ({e.source.file}:{e.source.line})" for e in sound.evidence)
    text = basis_text(sound.basis)
    return text.append(f" {quoted or sound.reason}".rstrip(), "dim")


def _direction(delivery: Delivery) -> str:
    words = [
        "" if delivery.emotion is Emotion.NEUTRAL else delivery.emotion.value,
        "" if delivery.loudness is Loudness.NORMAL else delivery.loudness.value,
        *(state.value for state in delivery.vocalisations),
    ]
    return ", ".join(word for word in words if word)
