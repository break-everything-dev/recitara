"""How things look on the terminal."""

from collections.abc import Sequence
from typing import Any

from rich.console import Console
from rich.table import Table
from rich.text import Text

from recitara.contract.projects import ChapterInfo, CheckCounts, ProjectDetail, ProjectSummary
from recitara.contract.settings import Setting, in_words
from recitara.contract.words import WordInfo
from recitara.domain.cast import Cast, Character
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.report import ChapterReport, ClipReport, Verdict, WordIssueKind
from recitara.domain.voice import VoiceDesign
from recitara.project.wording import duration_text

_BASIS = {
    Basis.DOCUMENTED: ("documented", "green"),
    Basis.INFERRED: ("inferred", "yellow"),
    Basis.DEFAULT: ("default", "dim"),
    Basis.USER: ("yours", "cyan"),
}
_VERDICT = {
    Verdict.PASS: ("ok", "green"),
    Verdict.WARN: ("warning", "yellow"),
    Verdict.FAIL: ("failed", "red"),
    Verdict.SKIPPED: ("unchecked", "dim"),
}


def _table(*columns: str, title: str = "") -> Table:
    table = Table(box=None, pad_edge=False, title=title or None, title_justify="left")
    for column in columns:
        name = column.rstrip(">")
        table.add_column(name, justify="right" if column.endswith(">") else "left")
    return table


def projects(found: Sequence[ProjectSummary]) -> Table:
    """List projects with the first thing that still has to be done."""
    table = _table("Project", "Title", "Author", "Words>", "Chapters>", "State")
    for project in found:
        if project.problem:
            table.add_row(project.id, "", "", "", "", Text(project.problem, style="red"))
            continue
        stages = project.stages
        steps = (stages.analysed, stages.cast, stages.rendered, stages.exported)
        state = next((step.message for step in steps if step.message), "Finished.")
        table.add_row(
            project.id,
            project.title,
            project.author,
            f"{project.words:,}",
            str(project.chapters),
            state,
        )
    return table


def chapters(detail: ProjectDetail, listed: Sequence[ChapterInfo]) -> Table:
    """List the chapters of a book."""
    by = f" by {detail.metadata.author}" if detail.metadata.author else ""
    table = _table("No.>", "Chapter", "Words>", title=f"{detail.metadata.title}{by}")
    for chapter in listed:
        table.add_row(str(chapter.index + 1), chapter.title, f"{chapter.words:,}")
    return table


def settings(listed: Sequence[Setting]) -> Table:
    """List settings with their values, what they do and what they take."""
    table = _table("Name", "Value", "What it does")
    for setting in listed:
        value = Text(in_words(setting.value) or "–", style="cyan" if setting.changed else "")
        if setting.changed:
            value.append(f"\ndefault: {in_words(setting.default) or 'empty'}", style="dim")
        about = Text(setting.about).append(f"\nTakes {setting.accepts}.", style="dim")
        table.add_row(setting.name, value, about)
    return table


# --- The cast ------------------------------------------------------------------------------


def print_cast(console: Console, cast: Cast, engine: str) -> None:
    """Print the character dictionary: every claim with how we know it and where to look."""
    for character in cast.characters:
        _print_character(console, cast, character, engine)


def _print_character(console: Console, cast: Cast, character: Character, engine: str) -> None:
    heading = Text(character.name, style="bold")
    facts = [character.id, character.role.value, f"{character.line_count} lines"]
    if cast.narrator_is == character.id:
        facts.append("tells the story")
    if not character.reuse_voice:
        facts.append("new voice in the next book")
    console.print(heading.append(f"  {', '.join(facts)}", style="dim"))
    if character.aliases:
        console.print(f"  Also: {', '.join(character.aliases)}")
    if character.summary:
        console.print(f"  {character.summary}")
    voice = character.voices.get(engine)
    sound = (voice.label or str(voice.params)) if voice else "none yet"
    console.print(f"  Voice: {sound}{' (locked)' if character.voice_locked else ''}")
    table = _table("", "What", "Value", "How we know", "Where or why")
    for trait in character.traits:
        table.add_row(*_claim(trait.attribute, trait.detail))
    for row in _design_rows(character.design):
        table.add_row(*row)
    for phase in character.phases:
        since = f"from chapter {phase.chapter + 1}, paragraph {phase.paragraph + 1}"
        manner = "changing gradually until then" if phase.glide else ""
        table.add_row("", phase.label, since, "", manner)
        for row in _design_rows(phase.design):
            table.add_row(*row)
    if table.row_count:
        console.print(table)
    console.print()


def _design_rows(design: VoiceDesign) -> list[tuple[str | Text, ...]]:
    claims = [
        (name, getattr(design, name)) for name in VoiceDesign.model_fields if name != "description"
    ]
    return [_claim(name, claim) for name, claim in claims if claim.basis is not Basis.DEFAULT]


def words(listed: Sequence[WordInfo]) -> Table:
    """List words that a voice might stumble over, with how they are said."""
    table = _table("Word", "Said", "", "Times>", "First place")
    for word in listed:
        known = basis_text(word.basis) if word.basis is not Basis.DEFAULT else Text("by the voice")
        doubt = Text("" if word.sure else "?", style="yellow")
        table.add_row(
            Text(word.written),
            Text.assemble(word.said, doubt),
            known,
            str(word.count),
            Text(word.sentence, overflow="ellipsis", no_wrap=True),
        )
    return table


def basis_text(basis: Basis) -> Text:
    """Return how we know something, in one coloured word."""
    word, colour = _BASIS[basis]
    return Text(word, style=colour)


def _claim(name: str, claim: Attributed[Any]) -> tuple[str | Text, ...]:
    value = claim.value
    shown = ", ".join(map(str, value)) if isinstance(value, tuple) else str(value)
    places = [f"“{e.quote}” ({e.source.file}:{e.source.line})" for e in claim.evidence]
    return ("", name, shown, basis_text(claim.basis), "; ".join(places) or claim.reason)


# --- The checks ----------------------------------------------------------------------------


def print_report(console: Console, title: str, report: ChapterReport) -> None:
    """Print the outcome for a chapter, and every line that did not simply pass."""
    counts = CheckCounts.of(report)
    console.print(
        Text(f"{report.chapter + 1}. {title}", style="bold").append(
            f"  {duration_text(report.duration_s)}, {counts.passed} ok, "
            f"{counts.warnings} doubtful, {counts.failed} failed, "
            + (f"{counts.accepted} found fine by you, " if counts.accepted else "")
            + f"{counts.skipped} unchecked",
            style="dim",
        )
    )
    noteworthy = [c for c in report.clips if c.needs_attention]
    if not noteworthy:
        return
    table = _table("", "At>", "Result", "Speaker", "Text", "What is wrong")
    for clip in noteworthy:
        word, colour = _VERDICT[clip.verdict]
        minutes, seconds = divmod(int(clip.start_s), 60)
        table.add_row(
            "",
            f"{minutes}:{seconds:02}",
            Text(word, style=colour),
            clip.speaker,
            clip.expected,
            _problems(clip),
        )
    console.print(table)


def _problems(clip: ClipReport) -> str:
    wording = {
        WordIssueKind.MISSING: "“{expected}” is missing",
        WordIssueKind.EXTRA: "“{heard}” was added",
        WordIssueKind.DIFFERENT: "“{heard}” instead of “{expected}”",
    }
    words = [
        wording[issue.kind].format(expected=issue.expected, heard=issue.heard)
        for issue in clip.transcript.issues
    ]
    names = [
        f"“{word.word}” should sound like “{word.respelling}”, heard “{word.heard}”"
        for word in clip.words
        if word.verdict in {Verdict.WARN, Verdict.FAIL}
    ]
    found = [*clip.audibility.problems, *names, *words]
    if not found and clip.transcript.match > 0.99:
        found = [f"heard “{clip.transcript.heard}”"]
    return "; ".join(found) or f"only {clip.transcript.match:.0%} of the words were recognised"
