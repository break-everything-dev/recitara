"""``recitara words``: how names and unusual words are said, and how you want them said."""

from pathlib import Path
from typing import Annotated

import typer

from recitara.cli import tables
from recitara.cli.options import JsonOption, ProjectArg
from recitara.cli.session import Session, session

_FIRST = 30


def words(
    ctx: typer.Context,
    project: ProjectArg,
    hear: Annotated[str, typer.Option(metavar="WORD", help="Write how it sounds to --out.")] = "",
    said: Annotated[
        str, typer.Option("--as", metavar="HOW", help="With --hear: try this, without keeping it.")
    ] = "",
    alone: Annotated[
        bool, typer.Option(help="With --hear: the word without its sentence.")
    ] = False,
    out: Annotated[Path | None, typer.Option(help="With --hear. Default: WORD.wav")] = None,
    put: Annotated[
        list[str] | None,
        typer.Option("--set", metavar="WORD=HOW", help="Say it like this, e.g. Siobhan=shih-VAWN."),
    ] = None,
    forget: Annotated[
        list[str] | None, typer.Option(metavar="WORD", help="Forget what you had set.")
    ] = None,
    show_all: Annotated[
        bool, typer.Option("--all", help=f"Every word, not only the first {_FIRST}.")
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """List names and unusual words, the most doubtful and frequent first; hear and change them.

    HOW is written in syllables with the stressed one in capitals (her-MY-uh-nee), in phonetic
    script between slashes (/hərˈmaɪəni/), or as any spelling that sounds right.
    """
    run = session(ctx)
    if hear:
        _write_sound(run, project, hear, said, alone=alone, out=out)
        return
    for entry in put or ():
        word, equals, how = entry.partition("=")
        if not (word.strip() and equals and how.strip()):
            raise typer.BadParameter(f"“{entry}” is not of the form WORD=HOW.", param_hint="--set")
        run.studio.words.decide(project, word, how)
    for word in forget or ():
        run.studio.words.decide(project, word, "")
    listed = run.studio.words.all(project)
    if as_json:
        run.print_json(listed)
        return
    if put or forget:
        run.out.print(f"Kept. Next: recitara render {project}")
        return
    shown = listed if show_all else listed[:_FIRST]
    if not shown:
        run.out.print("There are no unusual words in this book.")
        return
    run.out.print(tables.words(shown))
    if len(shown) < len(listed):
        run.note(f"{len(listed) - len(shown)} more, rarer or less doubtful: --all shows them.")


def _write_sound(
    run: Session, project: str, word: str, said: str, *, alone: bool, out: Path | None
) -> None:
    from recitara.project.listening import to_wav

    heard = run.studio.listening.word(project, word, said=said, in_sentence=not alone)
    target = out or Path(f"{word}.wav")
    target.write_bytes(to_wav(heard.clip))
    run.out.print(str(target), soft_wrap=True)
