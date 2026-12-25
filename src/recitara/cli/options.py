"""Options that several commands share, so they read the same everywhere."""

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer
from pydantic import JsonValue

from recitara.contract.errors import InvalidChangeError
from recitara.contract.settings import understand_all
from recitara.domain.settings import AudioFormat, ProductionSettings

ProjectArg = Annotated[str, typer.Argument(help="Project id, as shown by `recitara projects`.")]
ChaptersOption = Annotated[
    str | None, typer.Option("--chapters", help="Only these chapters, e.g. 1-3,7.")
]
LlmOption = Annotated[
    str | None,
    typer.Option(
        "--llm",
        help="Language model as provider:model, e.g. ollama:qwen3:8b. 'none' reads by rules. "
        "With anthropic, openai or a server elsewhere, the text of the book is sent there.",
    ),
]
JsonOption = Annotated[bool, typer.Option("--json", help="Print the result as JSON.")]
OutOption = Annotated[
    Path | None, typer.Option("--out", help="Write here instead of the project's output folder.")
]
FootnotesOption = Annotated[
    bool, typer.Option("--footnotes", help="Read footnotes aloud, too, where the text has them.")
]
CaptionsOption = Annotated[
    bool, typer.Option("--captions", help="Read the captions of pictures aloud, too.")
]
YesOption = Annotated[bool, typer.Option("--yes", "-y", help="Do it without asking.")]
DownloadOption = Annotated[
    bool, typer.Option("--yes", "-y", help="Download what is missing without asking.")
]
BackgroundOption = Annotated[
    bool,
    typer.Option("--background", "-b", help="Start it and return at once; see `recitara jobs`."),
]
FormatOption = Annotated[
    str | None, typer.Option("--format", help="Comma-separated: mp3, m4b, m4a, opus, flac, wav.")
]
SetOption = Annotated[
    list[str] | None,
    typer.Option(
        "--set",
        metavar="NAME=VALUE",
        help="Change any setting of the book, e.g. pauses.sentence=0.8. May be repeated; "
        "`recitara settings BOOK` shows them all.",
    ),
]


def chosen_settings(entries: Sequence[str] | None) -> dict[str, JsonValue]:
    """Read the values of ``--set``, by the names of the settings."""
    try:
        return understand_all(ProductionSettings, entries or ())
    except InvalidChangeError as error:
        raise typer.BadParameter(str(error), param_hint="--set") from error


def whole_line(part: str) -> str:
    """Return the line that a recording belongs to: `c0-p1-s0` for `c0-p1-s0-u1`."""
    return re.sub(r"-u\d+$", "", part)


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
