"""Options that several commands share, so they read the same everywhere."""

import re
from pathlib import Path
from typing import Annotated

import typer

from recitara.domain.settings import AudioFormat

ProjectArg = Annotated[str, typer.Argument(help="Project id, as shown by `recitara projects`.")]
ChaptersOption = Annotated[
    str | None, typer.Option("--chapters", help="Only these chapters, e.g. 1-3,7.")
]
LlmOption = Annotated[
    str | None,
    typer.Option(
        "--llm",
        help="Language model as provider:model, e.g. ollama:qwen3:8b. 'none' reads by rules.",
    ),
]
JsonOption = Annotated[bool, typer.Option("--json", help="Print the result as JSON.")]
OutOption = Annotated[
    Path | None, typer.Option("--out", help="Write here instead of the project's output folder.")
]
BackgroundOption = Annotated[
    bool,
    typer.Option("--background", "-b", help="Start it and return at once; see `recitara jobs`."),
]
FormatOption = Annotated[
    str | None, typer.Option("--format", help="Comma-separated: mp3, m4b, m4a, opus, flac, wav.")
]


def chapter_of(part: str) -> int:
    """Return the index of the chapter that a line, a sound or a scene is in."""
    found = re.match(r"c(\d+)-", part)
    if found is None:
        raise typer.BadParameter(f"“{part}” is not an id from `recitara script show`.")
    return int(found[1])


def audio_formats(text: str) -> tuple[AudioFormat, ...]:
    """Turn 'mp3,m4b' into formats."""
    names = [name.strip().lower() for name in text.split(",") if name.strip()]
    known = {audio_format.value: audio_format for audio_format in AudioFormat}
    unknown = [name for name in names if name not in known]
    if unknown or not names:
        raise typer.BadParameter(f"“{text}” is not a list of formats. Known: {', '.join(known)}.")
    return tuple(dict.fromkeys(known[name] for name in names))
