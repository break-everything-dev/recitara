"""Small working stand-ins for the feature packages.

They do the real thing in miniature: the engine makes a tone per word, the analysis finds
'"…," said Alice', the renderer writes a FLAC file. Only the store, the use cases and the
interfaces on top are real.
"""

import re
import zipfile
from collections.abc import Collection, Sequence
from pathlib import Path

import numpy as np
import soundfile

from recitara.analysis import Analysis
from recitara.contract.casts import MergeAction, MergeEntry, MergeReport
from recitara.contract.downloads import Download
from recitara.contract.projects import TimelineEntry
from recitara.contract.services import CatalogueEntry
from recitara.domain.book import (
    Book,
    BookMetadata,
    Chapter,
    Paragraph,
    ParagraphKind,
    SourceRef,
    Span,
)
from recitara.domain.cast import Cast, Character, CharacterRole
from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.evidence import Attributed, Basis, Evidence
from recitara.domain.pronunciation import WordList
from recitara.domain.report import (
    AudibilityCheck,
    ChapterReport,
    ClipReport,
    TranscriptCheck,
    Verdict,
)
from recitara.domain.script import ChapterScript, Scene, Segment, SegmentKind
from recitara.domain.settings import CastMode
from recitara.domain.voice import EngineVoice, Gender, VoiceCard
from recitara.export import FinishedChapter
from recitara.llm import ProviderInfo
from recitara.ports import (
    EngineUnavailableError,
    HeardWord,
    NullProgress,
    RecitaraError,
    SoundAsset,
    SpeechRequest,
)
from recitara.project.toolbox import Toolbox
from recitara.render import RenderedChapter, SoundCredit

RATE = 8000

BOOK = """The Door

"Who is there?" said Alice.

Nobody answered. The door creaked.

"Only the wind," said Tom.

CHAPTER The Window

"Look at the garden," said Alice.

It had begun to rain.

CHAPTER The Roof

The roof was silent all night long.
"""


# --- Ingest ------------------------------------------------------------------------------


def load_book(paths: Sequence[Path], *, options=None, progress=None) -> Book:
    files = [f for p in paths for f in (sorted(p.rglob("*")) if p.is_dir() else [p])]
    files = [f for f in files if f.is_file()]
    text = "\n\nCHAPTER ".join(f.read_text(encoding="utf-8").strip() for f in files)
    if "unreadable" in text:
        raise RecitaraError("This file is damaged.")
    parts = [part.strip() for part in text.split("CHAPTER ")]
    chapters = tuple(_chapter(i, part, files[0].name) for i, part in enumerate(parts))
    title = (options.title if options else "") or files[0].stem.replace("_", " ").title()
    return Book(metadata=BookMetadata(title=title, author="A. Nonymous"), chapters=chapters)


def _chapter(index: int, text: str, file: str) -> Chapter:
    paragraphs = []
    for number, match in enumerate(re.finditer(r"[^\n]+(?:\n[^\n]+)*", text)):
        paragraphs.append(
            Paragraph(
                index=number,
                start=match.start(),
                end=match.end(),
                kind=ParagraphKind.HEADING if number == 0 else ParagraphKind.BODY,
                source=SourceRef(file=file, line=number + 1),
            )
        )
    title = text.splitlines()[0]
    return Chapter(index=index, title=title, text=text, paragraphs=tuple(paragraphs))


# --- Analysis ----------------------------------------------------------------------------


def analyse_book(
    book: Book, model, *, existing_cast=None, chapters=None, cache_dir=None, progress=None
) -> Analysis:
    progress = progress or NullProgress()
    cast = existing_cast or Cast()
    if cast.get("narrator") is None:
        cast = cast.replace(Character(id="narrator", name="Narrator", role=CharacterRole.NARRATOR))
    scripts = []
    for chapter in book.chapters:
        progress.update("analyse", chapter.index, len(book.chapters), chapter.title)
        segments: list[Segment] = []
        for p in chapter.paragraphs:
            quote = re.match(r'"[^"]+"', chapter.slice(p.start, p.end))
            said = re.search(r"said (\w+)", chapter.slice(p.start, p.end))
            cut = p.start
            if quote and said:
                cut = p.start + quote.end()
                speaker = said[1].lower()
                if cast.get(speaker) is None:
                    cast = cast.replace(_character(speaker, said[1], chapter, p))
                segments.append(_segment(chapter, p, 0, p.start, cut, speaker))
            segments.append(_segment(chapter, p, 1, cut, p.end, "narrator"))
        if chapters is None or chapter.index in chapters:
            scripts.append(_script(chapter, segments))
    return Analysis(cast=cast, scripts=tuple(scripts))


def _script(chapter: Chapter, segments: list[Segment]) -> ChapterScript:
    last = chapter.paragraphs[-1].index
    scene = Scene(
        id=f"c{chapter.index}-scene0", first_paragraph=0, last_paragraph=last, mood="calm"
    )
    return ChapterScript(chapter=chapter.index, segments=tuple(segments), scenes=(scene,))


def _character(character_id: str, name: str, chapter: Chapter, p: Paragraph) -> Character:
    gender = Gender.FEMALE if name == "Alice" else Gender.MALE
    evidence = Evidence(
        quote=f"said {name}",
        span=Span(chapter=chapter.index, start=p.start, end=p.end),
        source=p.source,
    )
    design = Character(id=character_id, name=name).design.model_copy(
        update={
            "gender": Attributed(
                value=gender, basis=Basis.DOCUMENTED, confidence=0.9, evidence=(evidence,)
            )
        }
    )
    return Character(id=character_id, name=name, design=design)


def _segment(chapter: Chapter, p: Paragraph, n: int, start: int, end: int, speaker: str) -> Segment:
    heading = p.kind is ParagraphKind.HEADING
    kind = SegmentKind.HEADING if heading else SegmentKind.NARRATION
    return Segment(
        id=f"c{chapter.index}-p{p.index}-s{n}",
        start=start,
        end=end,
        paragraph=p.index,
        kind=kind if speaker == "narrator" else SegmentKind.DIALOGUE,
        speaker=speaker,
        speaker_basis=Basis.INFERRED,
        speaker_confidence=0.5 if speaker == "tom" else 0.9,
    )


# --- Casting -----------------------------------------------------------------------------


def design_voice(character: Character) -> Character:
    if character.design.description:
        return character
    described = f"The voice of {character.name}."
    return character.model_copy(
        update={"design": character.design.model_copy(update={"description": described})}
    )


def assign_voices(
    cast: Cast, engine, *, seed: int = 0, only: Collection[str] | None = None, force: bool = False
) -> Cast:
    name = engine.info.id
    for character in cast.characters:
        if (only is not None and character.id not in only) or character.voice_locked:
            continue
        taken = [c.voices[name] for c in cast.characters if name in c.voices]

        def dressed(wearer, others=()):
            if name in wearer.voices and not force:
                return wearer
            voice = engine.cast_voice(wearer.design, taken=others, seed=seed)
            return wearer.model_copy(update={"voices": {**wearer.voices, name: voice}})

        phases = tuple(dressed(phase) for phase in character.phases)
        cast = cast.replace(dressed(character, taken).model_copy(update={"phases": phases}))
    return cast


def export_cast(cast: Cast, target: Path) -> Path:
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("cast.json", cast.model_dump_json())
    return target


def import_cast(source: Path, voices_dir: Path) -> Cast:
    try:
        with zipfile.ZipFile(source) as archive:
            return Cast.model_validate_json(archive.read("cast.json"))
    except zipfile.BadZipFile as error:
        raise RecitaraError("This is not a cast file.") from error


def merge_cast(current: Cast, imported: Cast) -> tuple[Cast, MergeReport]:
    entries = []
    for theirs in imported.characters:
        ours = current.get(theirs.id)
        voices = theirs.voices if theirs.reuse_voice else {}
        merged = (ours or theirs).model_copy(update={"voices": voices})
        current = current.replace(merged)
        action = MergeAction.REUSED if theirs.reuse_voice else MergeAction.NEW_VOICE
        entries.append(MergeEntry(character_id=theirs.id, name=theirs.name, action=action))
    return current, MergeReport(entries=tuple(entries))


# --- Speech ------------------------------------------------------------------------------


class ToneEngine:
    """Says every word as a tone whose pitch is the voice."""

    def __init__(
        self,
        engine_id: str = "tones",
        *,
        tier: EngineTier = EngineTier.LOCAL,
        languages: tuple[str, ...] = ("en",),
        credit: str = "",
        private_use: bool = False,
    ) -> None:
        self._info = EngineInfo(
            id=engine_id,
            name=engine_id.title(),
            tier=tier,
            summary="Tones instead of words",
            licence="MIT",
            credit=credit,
            private_use=private_use,
            capabilities=EngineCapabilities(deterministic=True, languages=languages),
        )
        self.available = True
        self.is_only_a_download_away = False
        self.closed = 0
        self.said: list[SpeechRequest] = []

    @property
    def info(self) -> EngineInfo:
        return self._info

    def status(self) -> EngineStatus:
        if self.available:
            return EngineStatus(available=True)
        return EngineStatus(
            available=False,
            reason="It is not installed.",
            fix="Run: recitara engines install",
            fetched_when_needed=self.is_only_a_download_away,
        )

    def voices(self, language: str = "en") -> list[VoiceCard]:
        return [VoiceCard(id="a", name="A", gender=Gender.NEUTRAL, age=30)]

    def cast_voice(self, design, *, taken=(), seed: int = 0) -> EngineVoice:
        used = {voice.params["hz"] for voice in taken}
        hertz = next(h for h in range(165 + design.age.value + seed, 4000, 10) if h not in used)
        return EngineVoice(engine=self.info.id, params={"hz": hertz}, label=f"{hertz} Hz")

    def foretell(self, words: Sequence[str]) -> dict[str, str]:
        """It would name the letters of 'Zbx', and says 'Zorblax' in a way of its own."""
        ways = {"Zorblax": "ˈzoʊrblæʃ", "Mbwetu": "ˌɛmˈbiːˈwɛtuː"}
        return {word: ways[word] for word in words if word in ways}

    def synthesise(self, request: SpeechRequest) -> AudioClip:
        self.said.append(request)
        length = int(0.05 * RATE) * max(1, len(request.text.split()))
        time = np.arange(length) / RATE
        tone = 0.3 * np.sin(2 * np.pi * float(request.voice.params["hz"]) * time)
        return AudioClip(tone.astype(np.float32), RATE)

    def close(self) -> None:
        self.closed += 1


class PerfectEars:
    name = "ears"

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> list[HeardWord]:
        return []


# --- Render ------------------------------------------------------------------------------


def render_segment(
    chapter, script, segment_id, cast, settings, *, engine, cache_dir, lexicon=None
) -> AudioClip:
    segment = next(s for s in script.segments if s.id == segment_id)
    single = settings.cast_mode is CastMode.SINGLE_READER
    speaker = cast.get("narrator" if single else segment.speaker) or cast.get("narrator")
    text = chapter.slice(segment.start, segment.end)
    for written, said in (lexicon.entries if lexicon else {}).items():
        text = text.replace(written, said)
    voice = speaker.voices[engine.info.id]
    return engine.synthesise(SpeechRequest(text=text, voice=voice, delivery=segment.delivery))


def render_chapter(
    chapter,
    script,
    cast,
    settings,
    *,
    engine,
    sounds,
    recogniser,
    target: Path,
    cache_dir: Path,
    lexicon=None,
    progress=None,
) -> RenderedChapter:
    progress = progress or NullProgress()
    cache_dir.mkdir(parents=True, exist_ok=True)
    position, pieces, timeline, clips = 0.0, [], [], []
    for number, segment in enumerate(script.segments):
        text = chapter.slice(segment.start, segment.end)
        progress.update("render", number, len(script.segments), text)
        clip = render_segment(
            chapter,
            script,
            segment.id,
            cast,
            settings,
            engine=engine,
            cache_dir=cache_dir,
            lexicon=lexicon,
        )
        pieces.append(clip.samples)
        end = position + clip.duration_s
        timeline.append(TimelineEntry(segment_id=segment.id, start_s=position, end_s=end))
        clips.append(_checked(segment, text, position, clip, recogniser))
        position = end
    (cache_dir / "clips").write_text("cached")
    soundfile.write(target, np.concatenate(pieces), RATE, format="FLAC")
    report = ChapterReport(
        chapter=chapter.index,
        clips=tuple(clips),
        recogniser=recogniser.name if recogniser else "",
        duration_s=position,
    )
    credit = SoundCredit(
        title="Wind",
        author="Ann",
        licence="CC0",
        source_url="https://x.test/w",
        server="files.test",
    )
    return RenderedChapter(
        chapter=chapter.index,
        path=target,
        duration_s=position,
        timeline=tuple(timeline),
        report=report,
        credits=(credit,) if sounds else (),
    )


def _checked(segment: Segment, text: str, start: float, clip: AudioClip, ears) -> ClipReport:
    bad = "creaked" in text  # One line of the test book always fails the check.
    heard = Verdict.FAIL if bad else Verdict.PASS
    return ClipReport(
        utterance_id=segment.id,
        segment_ids=(segment.id,),
        speaker=segment.speaker,
        expected=text,
        start_s=start,
        duration_s=clip.duration_s,
        audibility=AudibilityCheck(
            verdict=Verdict.PASS,
            loudness_db=float(np.abs(np.diff(clip.samples)).mean()),
            peak_db=-3,
            clipped_share=0,
            silent_share=0,
        ),
        transcript=TranscriptCheck(verdict=heard if ears else Verdict.SKIPPED, match=0.5),
    )


# --- Export and the rest -------------------------------------------------------------------


def export_book(
    metadata,
    chapters: Sequence[FinishedChapter],
    settings,
    out_dir: Path,
    *,
    cover=None,
    credits="",
    progress=None,
) -> list[Path]:
    written = []
    for audio_format in settings.formats:
        if audio_format.value == "m4b":
            file = out_dir / f"{metadata.title}.m4b"
            file.write_bytes(b"".join(c.master.read_bytes() for c in chapters))
            written.append(file)
            continue
        for chapter in chapters:
            file = out_dir / f"{chapter.index + 1:02} - {chapter.title}.{audio_format.value}"
            file.write_bytes(chapter.master.read_bytes())
            written.append(file)
    (out_dir / "credits.txt").write_text(credits, encoding="utf-8")
    return [*written, out_dir / "credits.txt"]


class Sounds:
    def find(self, description: str, *, loop: bool, seed: int = 0) -> SoundAsset | None:
        if description == "nothing":
            return None
        clip = AudioClip(np.zeros((RATE * 60, 2), dtype=np.float32), RATE)
        return SoundAsset(
            id="wind",
            title="Wind – très léger",
            clip=clip,
            loopable=loop,
            licence="CC0",
            server="files.test",
        )


class FakeModel:
    name = "fake:model"
    context_tokens = 8000

    def complete(self, **_: object) -> None:
        raise AssertionError("the fake analysis does not ask")


CATALOGUE_FILE = Download(
    id="catalogue", name="the catalogue", size_mb=5.6, hosts=("www.gutenberg.org",), here=True
)


def toolbox(*engines: ToneEngine, **replaced: object) -> Toolbox:
    """A box of fakes with the given engines; single tools can be replaced by name."""
    known = {engine.info.id: engine for engine in engines or (ToneEngine(),)}
    keys: dict[str, dict[str, str]] = {}

    def get_engine(engine_id: str, *, language: str = "") -> ToneEngine:
        able = [e for e in known.values() if e.info.capabilities.speaks(language or "en")]
        if engine_id != "auto":
            if language and known[engine_id] not in able:
                raise EngineUnavailableError(f"{engine_id} cannot read this language.")
            return known[engine_id]
        found = next((e for e in able if e.status().is_at_hand), None)
        if found is None:
            raise EngineUnavailableError("No speech engine is installed.")
        return found

    def install_engine(engine_id: str, progress=None) -> None:
        if progress:
            progress.update("download", 1, 2, "voices.bin")
        known[engine_id].available = True

    tools: dict[str, object] = {
        "load_book": load_book,
        "search_gutenberg": lambda q: [
            CatalogueEntry(
                id=14522, title=f"About {q}", url="https://www.gutenberg.org/ebooks/14522"
            )
        ],
        "download_gutenberg": lambda n, d: (d / f"pg{n}.txt").write_text(BOOK, encoding="utf-8"),
        "extract_cover": lambda _: None,
        "list_providers": lambda: [
            ProviderInfo(id="cloud", name="Cloud", needs_key=True, default_model="big"),
            ProviderInfo(id="home", name="Home", needs_key=False, default_model="small"),
            ProviderInfo(id="relay", name="By hand", needs_key=False, default_model=""),
        ],
        "create_language_model": lambda config: FakeModel(),
        "list_models": lambda config: ["small", "smaller"],
        "analyse_book": analyse_book,
        "list_words": lambda book, model, **_: WordList(),
        "design_voice": design_voice,
        "assign_voices": assign_voices,
        "export_cast": export_cast,
        "import_cast": import_cast,
        "merge_cast": merge_cast,
        "list_engines": lambda: [engine.info for engine in known.values()],
        "get_engine": get_engine,
        "install_engine": install_engine,
        "remove_engine": lambda engine_id: None,
        "set_speech_keys": keys.__setitem__,
        "create_recogniser": lambda name: PerfectEars(),
        "listening_model": lambda name="auto", language="en": None,
        "fetch_listening_model": lambda name="auto", language="en", progress=None: None,
        "catalogue": lambda: CATALOGUE_FILE,
        "fetch_catalogue": lambda progress: None,
        "fetch_all_sounds": lambda progress: None,
        "create_sound_library": lambda config: Sounds(),
        "render_chapter": render_chapter,
        "render_segment": render_segment,
        "export_book": export_book,
    }
    return Toolbox(**{**tools, **replaced})  # type: ignore[arg-type]
