"""The part of ``recitara script`` about what is heard around the voices."""

from pathlib import Path
from typing import Annotated

import typer

from recitara.cli.options import JsonOption, ProjectArg, chapter_of
from recitara.cli.script import SOUNDS, LineArg, app, describe_scene, describe_sound, text_of
from recitara.cli.session import session
from recitara.contract.editing.lines import TextRange, place_of
from recitara.contract.errors import NotFoundError
from recitara.domain.script import Room
from recitara.project.naming import slugify

LevelOption = Annotated[
    float | None,
    typer.Option(min=0, max=100, help="Loudness in per cent of the voice. Default: the usual."),
]
SceneArg = Annotated[str, typer.Argument(metavar="SCENE", help="Its id, as in `script show`.")]


@app.command("add-sound", rich_help_panel=SOUNDS)
def add_sound(
    ctx: typer.Context,
    project: ProjectArg,
    line: LineArg,
    sound: Annotated[str, typer.Argument(help="What is heard, in plain words: “door creaking”.")],
    at: Annotated[
        str, typer.Option(help="The words of the line that mention it. Default: its beginning.")
    ] = "",
    level: LevelOption = None,
    as_json: JsonOption = False,
) -> None:
    """Have a sound at a line, right where its words mention it."""
    from recitara.project.scripts import require_segment

    run = session(ctx)
    chapter = chapter_of(line)
    segment = require_segment(run.studio.scripts.get(project, chapter), line)
    page = run.studio.store.open(project).chapter(chapter)
    place = place_of(at, page.text, TextRange(segment.start, segment.end))
    cue = run.studio.sounds.add_cue(
        project,
        chapter,
        at=place.start,
        until=place.end,
        sound=sound,
        level=None if level is None else level / 100,
    ).part
    if as_json:
        run.print_json(cue)
        return
    words = " ".join(page.slice(*place).split())
    run.out.print(f"{cue.id}: {describe_sound(cue)}, at “{words}” in: {text_of(page, segment)}")
    run.out.print(f"Next: recitara render {project}", soft_wrap=True)


@app.command("remove-sound", rich_help_panel=SOUNDS)
def remove_sound(
    ctx: typer.Context,
    project: ProjectArg,
    sound: Annotated[str, typer.Argument(help="Its id, as shown by `script show`.")],
) -> None:
    """Take a sound out for good; a new analysis does not bring it back."""
    run = session(ctx)
    run.studio.sounds.remove_cue(project, chapter_of(sound), sound)
    run.out.print(f"Removed {sound}. Next: recitara render {project}")


@app.command("change-sound", rich_help_panel=SOUNDS)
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
    run.out.print(f"{cue.id} is now {describe_sound(cue)}. Next: recitara render {project}")


@app.command("try-sound", rich_help_panel=SOUNDS)
def try_sound(
    ctx: typer.Context,
    sound: Annotated[str, typer.Argument(help="What is to be heard, in plain words.")],
    throughout: Annotated[
        bool, typer.Option("--throughout", help="As a background that goes on, not a single sound.")
    ] = False,
    out: Annotated[Path | None, typer.Option(help="Default: a file named after the words.")] = None,
) -> None:
    """Write the sound that some words lead to into a file, before a book uses it.

    A recording that is not on this computer yet is downloaded, most of them from huggingface.co and
    a few from upload.wikimedia.org. If `offline` is on or `allow_sound_download` is off in
    `recitara config`, Recitara makes a sound of its own.
    """
    run = session(ctx)
    if coming := run.studio.downloads.for_sound(sound, loop=throughout):
        run.note(f"Downloading the recording, {coming.amount}.")
    found = run.client.sound(sound, loop=throughout)
    file = out or Path(f"{slugify(sound)}.wav")
    file.write_bytes(found.wav)
    by = f" by {found.author}" if found.author else ""
    page = f" Licence stated at {found.source_url}" if found.source_url else ""
    server = f", file from {found.server}" if page and found.server else ""
    run.note(f"{found.title}{by}, {found.licence}.{page}{server}")
    run.out.print(str(file), soft_wrap=True)


@app.command("scene", rich_help_panel=SOUNDS)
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
    setting: Annotated[
        str | None, typer.Option(help="Where it takes place, in your words. Only a label.")
    ] = None,
) -> None:
    """Change the background, the room or the place of a scene."""
    changes: dict[str, object] = {"room": room} if room is not None else {}
    if setting is not None:
        changes["setting"] = setting.strip()
    if background or silent:
        loudness = None if level is None else level / 100
        changes["ambience"] = [{"sound": b, "level": loudness} for b in background or ()]
    if not changes:
        raise typer.BadParameter("Say what to change: --background, --silent, --room or --setting.")
    run = session(ctx)
    changed = run.studio.sounds.update_scene(project, chapter_of(scene), scene, changes).part
    run.out.print(describe_scene(changed))
    run.out.print(f"Next: recitara render {project}")


@app.command("add-background", rich_help_panel=SOUNDS)
def add_background(
    ctx: typer.Context,
    project: ProjectArg,
    scene: SceneArg,
    sound: Annotated[str, typer.Argument(help="What is heard throughout: “forest wind”.")],
    level: LevelOption = None,
) -> None:
    """Add one background sound to a scene, and leave the others as they are."""
    _change_backgrounds(ctx, project, scene, add=sound, level=level)


@app.command("remove-background", rich_help_panel=SOUNDS)
def remove_background(
    ctx: typer.Context,
    project: ProjectArg,
    scene: SceneArg,
    sound: Annotated[str, typer.Argument(help="The one to take away, as `script show` names it.")],
) -> None:
    """Take one background sound of a scene away, and leave the others as they are."""
    _change_backgrounds(ctx, project, scene, remove=sound)


def _change_backgrounds(
    ctx: typer.Context,
    project: str,
    scene: str,
    *,
    add: str = "",
    remove: str = "",
    level: float | None = None,
) -> None:
    from recitara.project.sounds import require_scene

    run = session(ctx)
    chapter = chapter_of(scene)
    known = require_scene(run.studio.scripts.get(project, chapter), scene).ambience
    beds = [{"sound": bed.sound, "level": bed.level} for bed in known if bed.sound != remove]
    if remove and len(beds) == len(known):
        there = ", ".join(bed.sound for bed in known) or "nothing"
        raise NotFoundError(
            f"“{remove}” is not in the background of this scene. There is: {there}."
        )
    if add:
        beds.append({"sound": add, "level": None if level is None else level / 100})
    changed = run.studio.sounds.update_scene(project, chapter, scene, {"ambience": beds}).part
    run.out.print(describe_scene(changed))
    run.out.print(f"Next: recitara render {project}", soft_wrap=True)
