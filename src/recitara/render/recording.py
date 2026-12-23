"""Records one line: speak it, check it, try again if need be, keep the best take."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from threading import Lock

import numpy as np

from recitara import validation
from recitara.audio.activity import trim_silence
from recitara.audio.effects import apply_delivery
from recitara.audio.levels import from_db
from recitara.audio.loudness import integrated_loudness
from recitara.audio.resample import WORKING_RATE, resample
from recitara.audio.shaping import treatment_for
from recitara.audio.tone import high_pass
from recitara.audio.treatment import Treatment
from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Loudness
from recitara.domain.report import AudibilityCheck, ClipReport, TranscriptCheck, Verdict
from recitara.domain.script import SegmentKind
from recitara.domain.settings import ProductionSettings
from recitara.ports import (
    CancelledByUserError,
    EngineUnavailableError,
    RecitaraError,
    Recogniser,
    SaidAs,
    SpeechEngine,
    SpeechRequest,
)
from recitara.pronunciation.marking import sounds_between
from recitara.pronunciation.on_purpose import fluent
from recitara.render.cache import TakeRecord
from recitara.render.melody import draw_melody
from recitara.render.nuance import Nuance
from recitara.render.pauses import pause_inside
from recitara.render.sentences import halve
from recitara.render.timing import anchors_for
from recitara.render.utterances import Utterance

_PEAK_DBFS = -1.0
_SLOWER = 0.93


class RenderError(RecitaraError):
    """A chapter could not be finished."""


class LineRefusedError(RenderError):
    """The speech engine did not produce anything for one line, however often we asked."""


@dataclass(frozen=True, slots=True)
class _Attempt:
    """One way of getting a line spoken."""

    seed: int
    texts: tuple[str, ...]
    pace: float = 1.0
    other_way: bool = False
    """Tell the voice differently how the unusual words sound, because it made a mess of them."""


class Recorder:
    """Gets lines out of one speech engine, for one production."""

    def __init__(
        self, engine: SpeechEngine, recogniser: Recogniser | None, settings: ProductionSettings
    ) -> None:
        self._engine = engine
        self._recogniser = recogniser
        self._settings = settings
        # Recognisers are not promised to be thread-safe.
        self._listening = Lock()

    @property
    def check_identity(self) -> str:
        """Names the way takes are checked; results of another way do not count."""
        validation_settings = self._settings.validation
        if not validation_settings.enabled:
            return "off"
        name = self._recogniser.name if self._recogniser else "none"
        return f"{name}/{validation_settings.min_match}"

    def record(
        self, utterance: Utterance, written: str, request: SpeechRequest, nuance: Nuance
    ) -> tuple[AudioClip, TakeRecord]:
        """Speak until a take passes or the attempts run out; return the best one."""
        best: tuple[AudioClip, TakeRecord] | None = None
        problem: RecitaraError | None = None
        made = 0
        names_failed = changed = False
        for attempt in self._attempts(request):
            made += 1
            if names_failed and not changed:
                attempt = replace(attempt, texts=(request.text,), pace=1.0, other_way=True)
                changed = True
            try:
                clip = self._speak(request, attempt, nuance)
            except (EngineUnavailableError, CancelledByUserError):
                raise
            except RecitaraError as error:
                problem = error
                continue
            record = self.judge(utterance, written, clip, request)
            names_failed = any(word.verdict is Verdict.FAIL for word in record.report.words)
            if best is None or _quality(record.report) > _quality(best[1].report):
                best = clip, record
            if record.report.verdict is not Verdict.FAIL:
                break
        if best is None:
            raise LineRefusedError(str(problem)) from problem
        clip, record = best
        report = record.report.model_copy(update={"attempts": made})
        return clip, record.model_copy(update={"report": report})

    def judge(
        self, utterance: Utterance, written: str, clip: AudioClip, request: SpeechRequest
    ) -> TakeRecord:
        """Check a take against the page, and its unusual words against what was asked for."""
        settings = self._settings
        if settings.validation.enabled:
            with self._listening:
                report = validation.check_clip(
                    clip,
                    utterance_id=utterance.id,
                    segment_ids=utterance.segment_ids,
                    speaker=utterance.speaker,
                    expected=written.strip(),
                    recogniser=self._recogniser,
                    settings=settings.validation,
                    language=settings.language,
                    quiet=utterance.delivery.loudness is Loudness.WHISPER,
                    heading=utterance.kind is SegmentKind.HEADING,
                    line=request.text,
                    sounds=request.sounds,
                )
        else:
            report = _unchecked(utterance, written.strip())
        return TakeRecord(
            report=report.model_copy(update={"duration_s": clip.duration_s}),
            checked_with=self.check_identity,
            loudness_lufs=max(-100.0, integrated_loudness(clip.samples, clip.sample_rate)),
            anchors=anchors_for(written, clip, (), settings.language),
        )

    def time_words(self, record: TakeRecord, written: str, clip: AudioClip) -> TakeRecord:
        """Listen for when each word is spoken, instead of estimating it."""
        if self._recogniser is None:
            return record
        language = self._settings.language
        with self._listening:
            heard = self._recogniser.transcribe(clip, language=language)
        anchors = anchors_for(written, clip, heard, language)
        return record.model_copy(update={"anchors": anchors, "timed_by_ear": True})

    def _attempts(self, request: SpeechRequest) -> Iterator[_Attempt]:
        """Yield the first attempt and what to try when it fails.

        A new seed first, because most failures are bad luck; then shorter pieces, because
        the rest are engines losing their way in a long sentence. An engine that always
        gives the same answer skips the first remedy. (If it was the unusual words that went
        wrong, ``record`` has them said from a respelling before anything else is tried.)
        """
        repeats = self._engine.info.capabilities.deterministic
        texts: tuple[str, ...] = (request.text,)
        pace = 1.0
        yield _Attempt(request.seed, texts)
        for retry in range(1, self._settings.validation.max_retries + 1):
            if repeats or retry > 1:
                shorter = tuple(half for text in texts for half in halve(text))
                if shorter == texts:
                    pace *= _SLOWER
                texts = shorter
            yield _Attempt(request.seed + 1009 * retry, texts, pace)

    def _speak(self, request: SpeechRequest, attempt: _Attempt, nuance: Nuance) -> AudioClip:
        capabilities = self._engine.info.capabilities
        delivery = request.delivery
        if attempt.pace != 1.0:
            slower = max(0.6, delivery.pace * attempt.pace)
            delivery = delivery.model_copy(update={"pace": slower})
        texts, sounds = attempt.texts, request.sounds
        if attempt.other_way:
            text, sounds = _told_otherwise(request, phonemes=capabilities.phonemes)
            texts = (text,)
        parts: list[AudioClip] = []
        at = 0
        for index, text in enumerate(texts):
            start = at + len(text) - len(text.lstrip())
            at += len(text)
            clip = self._engine.synthesise(
                SpeechRequest(
                    text=text.strip(),
                    sounds=sounds_between(sounds, start, at),
                    voice=request.voice,
                    delivery=delivery,
                    language=request.language,
                    seed=attempt.seed,
                    previous_text=" ".join(texts[:index]) or request.previous_text,
                    next_text=" ".join(texts[index + 1 :]) or request.next_text,
                )
            )
            if len(clip.samples) == 0:
                raise RecitaraError("The speech engine returned no sound.")
            parts.append(trim_silence(_prepared(clip)))
        raw = _joined(parts, [pause_inside(t, self._settings.pauses) for t in attempt.texts])
        melody = Treatment(pitch_semitones=nuance.pitch, melody=draw_melody(raw, nuance))
        voice = treatment_for(request.voice.shaping).combine(melody)
        performed = apply_delivery(raw, delivery, capabilities, voice=voice)
        return _without_overs(trim_silence(performed))


def _prepared(clip: AudioClip) -> AudioClip:
    """Bring what an engine returns to the working rate, centred on zero."""
    samples = clip.samples if clip.samples.ndim == 1 else clip.samples.mean(axis=1)
    mono = resample(AudioClip(np.nan_to_num(samples), clip.sample_rate), WORKING_RATE)
    return AudioClip(high_pass(mono.samples, WORKING_RATE), WORKING_RATE)


def _joined(parts: Sequence[AudioClip], pauses: Sequence[float]) -> AudioClip:
    if len(parts) == 1:
        return parts[0]
    pieces = []
    for index, part in enumerate(parts):
        pieces.append(part.samples)
        if index < len(parts) - 1:
            pieces.append(np.zeros(round(pauses[index] * WORKING_RATE), dtype=np.float32))
    return AudioClip(np.concatenate(pieces), WORKING_RATE)


def _without_overs(clip: AudioClip) -> AudioClip:
    """Turn a clip down if it would not fit into the file; its level is set later anyway."""
    peak = float(np.max(np.abs(clip.samples), initial=0.0))
    ceiling = from_db(_PEAK_DBFS)
    if peak <= ceiling:
        return clip
    return AudioClip(clip.samples * np.float32(ceiling / peak), clip.sample_rate)


def _told_otherwise(request: SpeechRequest, *, phonemes: bool) -> tuple[str, tuple[SaidAs, ...]]:
    """Return a line whose unusual words went wrong, with other help for the voice.

    After phonemes it gets respellings. After respellings it gets the words as they are written,
    because it may know a name, which nobody can tell before. And nobody stammers any more.
    """
    text, sounds = fluent(request.text, request.sounds)
    if phonemes:
        return text, tuple(replace(s, ipa="") if s.respelling else s for s in sounds)
    return text, tuple(s for s in sounds if s.on_purpose)


def _quality(report: ClipReport) -> tuple[int, float]:
    order = (Verdict.FAIL, Verdict.WARN, Verdict.SKIPPED, Verdict.PASS)
    return order.index(report.verdict), report.transcript.match


def _unchecked(utterance: Utterance, expected: str) -> ClipReport:
    return ClipReport(
        utterance_id=utterance.id,
        segment_ids=utterance.segment_ids,
        speaker=utterance.speaker,
        expected=expected,
        audibility=AudibilityCheck(
            verdict=Verdict.SKIPPED, loudness_db=0, peak_db=0, clipped_share=0, silent_share=0
        ),
        transcript=TranscriptCheck(verdict=Verdict.SKIPPED, match=0),
    )
