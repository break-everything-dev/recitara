"""The part of ``recitara cast`` about how somebody sounds, from beginning to end of the book."""

from pathlib import Path
from typing import Annotated

import typer

from recitara.cli.cast import SOUND, app
from recitara.cli.following import telling_what_follows
from recitara.cli.options import JsonOption, ProjectArg
from recitara.cli.people import StretchOption, WhoArg, change, stretch_index
from recitara.cli.session import Session, session
from recitara.contract.editing.characters import describe, set_attribute, who_is
from recitara.contract.editing.phases import outcome, voice_of
from recitara.contract.editing.voices import MAX_TIMBRES, SCALES
from recitara.contract.wording.cast import MANNERS
from recitara.domain.cast import Character
from recitara.domain.voice import Gender, Timbre


def _amount(name: str, what: str) -> typer.models.OptionInfo:
    scale = SCALES[name]
    low, high = scale.low.lower(), scale.high.lower()
    option: typer.models.OptionInfo = typer.Option(
        min=scale.least, max=scale.most, help=f"{what}, from {low} to {high}."
    )
    return option


@app.command(rich_help_panel=SOUND)
def hear(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    text: Annotated[str, typer.Option(help="What they say. Without: one of their own lines.")] = "",
    manner: Annotated[str, typer.Option(help=f"How: {', '.join(MANNERS)}.")] = "plain",
    stretch: StretchOption = None,
    out: Annotated[Path | None, typer.Option(help="Where to write it. Default: WHO.wav")] = None,
) -> None:
    """Write a file with somebody's voice, to listen to it before anything is recorded."""
    if manner not in MANNERS:
        raise typer.BadParameter(f"Known are: {', '.join(MANNERS)}.", param_hint="--manner")
    run = session(ctx)
    character = who_is(run.client.cast(project).value, who)
    heard = run.client.audition(
        project,
        character.id,
        text=text,
        phase=stretch_index(character, stretch),
        delivery=MANNERS[manner][1],
    )
    file = out or Path(f"{character.id}.wav")
    file.write_bytes(heard.wav)
    run.note(f"{character.name} says: {heard.text}")
    run.out.print(str(file), soft_wrap=True)


@app.command(rich_help_panel=SOUND)
def voice(
    ctx: typer.Context,
    project: ProjectArg,
    who: WhoArg,
    gender: Annotated[Gender | None, typer.Option(help="Whose voice it is.")] = None,
    age: Annotated[int | None, _amount("age", "Age in years")] = None,
    pitch: Annotated[float | None, _amount("pitch", "Pitch for that age, 0 is usual")] = None,
    pace: Annotated[float | None, _amount("pace", "Pace, 1 is usual")] = None,
    energy: Annotated[float | None, _amount("energy", "Energy")] = None,
    timbre: Annotated[
        str | None,
        typer.Option(help=f'Up to {MAX_TIMBRES}, with commas: {", ".join(Timbre)}. "" for none.'),
    ] = None,
    accent: Annotated[
        str | None, typer.Option(help='E.g. en-US, en-IE or "en-GB (rural)"; "" for none.')
    ] = None,
    description: Annotated[
        str | None,
        typer.Option(help="The voice in a sentence or two, for engines that make one from words."),
    ] = None,
    stretch: StretchOption = None,
    as_json: JsonOption = False,
) -> None:
    """Change how somebody sounds. A voice that fits is looked for, unless theirs is locked."""
    chosen = {
        "gender": gender,
        "age": age,
        "pitch": pitch,
        "pace": pace,
        "energy": energy,
        "timbre": None if timbre is None else _timbres(timbre),
        "accent": accent,
    }
    wanted = {name: value for name, value in chosen.items() if value is not None}
    if not wanted and description is None:
        raise typer.BadParameter("Say what to change, for example --age 60.")

    def recipe(character: Character) -> Character:
        phase = stretch_index(character, stretch)
        for name, value in wanted.items():
            character = set_attribute(phase, name, value)(character)
        if description is not None:
            character = describe(phase, description.strip())(character)
        return character

    run = session(ctx)
    with telling_what_follows(run, project, quiet=as_json):
        before, after = change(run, project, who, recipe)
        _tell_voice(run, project, before, after, stretch, as_json=as_json)


@app.command(rich_help_panel=SOUND)
def recast(
    ctx: typer.Context, project: ProjectArg, who: WhoArg, as_json: JsonOption = False
) -> None:
    """Find somebody another voice that fits the same description."""
    run = session(ctx)
    before = who_is(run.client.cast(project).value, who)
    with telling_what_follows(run, project, quiet=as_json):
        after = run.client.recast(project, before.id).value
        _tell_voice(run, project, before, after, None, as_json=as_json)


def _timbres(text: str) -> list[Timbre]:
    words = [word.strip().lower() for word in text.split(",") if word.strip()]
    if len(words) > MAX_TIMBRES or not set(words) <= set(Timbre):
        raise typer.BadParameter(
            f"Up to {MAX_TIMBRES} of these: {', '.join(Timbre)}.", param_hint="--timbre"
        )
    return [Timbre(word) for word in dict.fromkeys(words)]


def _tell_voice(
    run: Session,
    project: str,
    before: Character,
    after: Character,
    stretch: int | None,
    *,
    as_json: bool,
) -> None:
    if as_json:
        run.print_json(after)
        return
    engine = run.studio.details.get(project).engine
    phase = stretch_index(after, stretch)
    now = voice_of(after, phase, engine)
    said = "" if after.voice_locked else outcome(voice_of(before, phase, engine), now).value
    run.out.print(f"Voice of {after.name}: {now.label if now else 'none yet'}. {said}".rstrip())
    if after.voice_locked:
        run.note(
            "It is locked, so it stays the same whatever the description says. To let it follow: "
            f"recitara cast unlock {project} {after.id}"
        )
    which = f" --stretch {stretch}" if stretch else ""
    run.note(f"Listen to it: recitara cast hear {project} {after.id}{which}")
