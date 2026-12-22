"""Performs a chapter from beginning to end. The other modules each do one step of it."""

import math
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from recitara import speechtext
from recitara.audio.levels import from_db
from recitara.audio.resample import WORKING_RATE
from recitara.domain.book import Chapter
from recitara.domain.cast import Cast
from recitara.domain.clip import AudioClip
from recitara.domain.report import ChapterReport
from recitara.domain.script import ChapterScript, Room, SegmentKind, verify_coverage
from recitara.domain.settings import CastMode, ProductionSettings, ReadingStyle
from recitara.ports import NullProgress, Progress, Recogniser, SoundLibrary, SpeechEngine
from recitara.render.cache import ClipCache, read_clip
from recitara.render.cues import choose_moments, make_room
from recitara.render.mastering import master
from recitara.render.mixing import Mixer, voice_level_db
from recitara.render.nuance import plan_nuances
from recitara.render.pauses import plan_pauses
from recitara.render.recording import RenderError
from recitara.render.result import RenderedChapter, SoundCredit
from recitara.render.soundstage import Soundstage, build_soundstage
from recitara.render.speaking import Performer, Take
from recitara.render.timeline import HEAD_S, Timeline, lay_out
from recitara.render.utterances import Utterance, has_words, plan_utterances
from recitara.speechtext import Lexicon

_WORDLESS = "There is nothing to read in this chapter, so all one hears is a short silence."


def render_chapter(
    chapter: Chapter,
    script: ChapterScript,
    cast: Cast,
    settings: ProductionSettings,
    *,
    engine: SpeechEngine,
    sounds: SoundLibrary | None,
    recogniser: Recogniser | None,
    target: Path,
    cache_dir: Path,
    lexicon: Lexicon | None = None,
    progress: Progress | None = None,
) -> RenderedChapter:
    """Render one chapter to a lossless master at ``target`` (FLAC).

    A chapter without words, such as an ornament on a page of its own, becomes a short
    silence, and the report says so.
    """
    report = progress or NullProgress()
    verify_coverage(chapter, script)
    utterances = _plan(chapter, script, settings, engine, lexicon)
    performer = Performer(
        chapter,
        cast,
        settings,
        engine=engine,
        recogniser=recogniser,
        cache=ClipCache(cache_dir),
        lexicon=lexicon,
    )
    cued = _cued(script, settings, utterances) if sounds is not None else set()
    nuances = plan_nuances(chapter, utterances, settings)
    takes = performer.perform_all(utterances, nuances, report, time_words_of=cued)
    total = len(takes)
    report.update("render", total, total, "Mixing")

    pauses = plan_pauses(chapter, script, utterances, settings)
    timeline, stage = _stage(chapter, script, settings, takes, pauses, sounds)
    mixer = Mixer(
        timeline,
        _rooms(script, settings, timeline),
        stage,
        stereo=settings.soundscape.enabled,
        loudness_lufs=settings.output.loudness_lufs,
        seed=settings.seed,
    )
    mastered = master(
        mixer,
        settings.output,
        target,
        on_block=lambda: report.update("render", total, total, "Mixing"),
    )
    return RenderedChapter(
        chapter=chapter.index,
        path=target,
        duration_s=mastered.duration_s,
        timeline=timeline.entries(script),
        report=ChapterReport(
            chapter=chapter.index,
            clips=tuple(
                p.take.report.model_copy(update={"start_s": round(p.start_s, 3)})
                for p in timeline.placed
            ),
            recogniser=recogniser.name if recogniser else "",
            duration_s=mastered.duration_s,
            loudness_lufs=_measured(mastered.loudness_lufs) if takes else None,
            peak_dbtp=_measured(mastered.peak_dbtp),
            remarks=() if takes else (_WORDLESS,),
        ),
        credits=tuple(
            SoundCredit(title=a.title, author=a.author, licence=a.licence, source_url=a.source_url)
            for a in stage.assets
        ),
    )


def render_segment(
    chapter: Chapter,
    script: ChapterScript,
    segment_id: str,
    cast: Cast,
    settings: ProductionSettings,
    *,
    engine: SpeechEngine,
    cache_dir: Path,
    lexicon: Lexicon | None = None,
) -> AudioClip:
    """Render a single segment, dry, exactly as it would sound in the chapter.

    If its first or last sentence shares a take with a neighbour, that is heard too.
    """
    if not any(s.id == segment_id for s in script.segments):
        raise RenderError(f"There is no line {segment_id!r} in chapter {chapter.index + 1}.")
    everything = _plan(chapter, script, settings, engine, lexicon)
    context = zip(
        everything,
        plan_nuances(chapter, everything, settings),
        plan_pauses(chapter, script, everything, settings),
        strict=True,
    )
    chosen = [(u, nuance, pause) for u, nuance, pause in context if segment_id in u.segment_ids]
    if not chosen:
        return AudioClip(np.zeros(WORKING_RATE // 10, dtype=np.float32), WORKING_RATE)
    utterances, nuances, pauses = (list(column) for column in zip(*chosen, strict=True))
    performer = Performer(
        chapter,
        cast,
        settings,
        engine=engine,
        recogniser=None,
        cache=ClipCache(cache_dir),
        lexicon=lexicon,
    )
    takes = performer.perform_all(utterances, nuances, NullProgress())
    timeline = lay_out(takes, pauses, settings.reading_style)
    first, last = timeline.placed[0], timeline.placed[-1]
    voice_db = voice_level_db(settings.output.loudness_lufs, stereo=settings.soundscape.enabled)
    out = np.zeros(round((last.end_s - first.start_s) * WORKING_RATE) + 1, dtype=np.float32)
    for placed in timeline.placed:
        at = round((placed.start_s - first.start_s) * WORKING_RATE)
        clip = read_clip(placed.take.audio).samples[: len(out) - at]
        out[at : at + len(clip)] += clip * from_db(voice_db + placed.gain_db)
    peak, ceiling = float(np.max(np.abs(out))), from_db(settings.output.peak_dbtp)
    return AudioClip(out * np.float32(min(1.0, ceiling / max(peak, 1e-9))), WORKING_RATE)


def _plan(
    chapter: Chapter,
    script: ChapterScript,
    settings: ProductionSettings,
    engine: SpeechEngine,
    lexicon: Lexicon | None,
) -> list[Utterance]:
    """Plan the utterances, leaving out any that consist of nothing but punctuation."""

    def spoken_length(text: str) -> int:
        return len(speechtext.to_spoken(text, language=settings.language, lexicon=lexicon))

    planned = plan_utterances(
        chapter,
        script,
        settings,
        max_chars=engine.info.capabilities.max_chars,
        spoken_length=spoken_length,
    )
    return [u for u in planned if has_words(chapter.slice(u.start, u.end))]


def _cued(
    script: ChapterScript, settings: ProductionSettings, utterances: Sequence[Utterance]
) -> set[str]:
    """Return the utterances in which a sound is mentioned that will be heard."""
    if not settings.soundscape.enabled or settings.reading_style is not ReadingStyle.DRAMATIC:
        return set()
    return {u.id for u in utterances for c in script.cues if c.at < u.end and u.start < c.until}


def _stage(
    chapter: Chapter,
    script: ChapterScript,
    settings: ProductionSettings,
    takes: Sequence[Take],
    pauses: Sequence[float],
    sounds: SoundLibrary | None,
) -> tuple[Timeline, Soundstage]:
    """Place the takes and what is heard behind them, which may ask for a longer pause."""
    style = settings.reading_style
    if not takes:
        return Timeline((), HEAD_S + settings.pauses.chapter_end), Soundstage()
    timeline = lay_out(takes, pauses, style)
    if sounds is None or not settings.soundscape.enabled:
        return timeline, Soundstage()
    moments = choose_moments(script, timeline) if style is ReadingStyle.DRAMATIC else []
    if moments:
        timeline = lay_out(takes, make_room(moments, timeline, pauses), style)
        moments = choose_moments(script, timeline)
    stage = build_soundstage(chapter, script.scenes, moments, timeline, sounds, settings)
    return timeline, stage


def _rooms(script: ChapterScript, settings: ProductionSettings, timeline: Timeline) -> list[Room]:
    """Return the room each take is heard in.

    Only characters stand in the scene. The narrator is always close and dry, so listeners
    know who is telling the story; so is a single reader, who is in no scene at all.
    """
    scape = settings.soundscape
    acoustic = scape.enabled and scape.room_acoustics and settings.cast_mode is CastMode.FULL_CAST
    rooms: list[Room] = []
    for placed in timeline.placed:
        utterance = placed.take.utterance
        room = Room.NONE
        if acoustic and utterance.kind is SegmentKind.DIALOGUE:
            room = next(
                (
                    s.room
                    for s in script.scenes
                    if s.first_paragraph <= utterance.paragraph <= s.last_paragraph
                ),
                Room.NONE,
            )
        rooms.append(room)
    return rooms


def _measured(level: float) -> float | None:
    return round(level, 2) if math.isfinite(level) else None
