"""Speaks a whole chapter, reusing every take that is already there."""

from collections.abc import Collection, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, replace
from pathlib import Path

from recitara import casting, speechtext
from recitara.domain.book import Chapter
from recitara.domain.cast import Cast
from recitara.domain.delivery import Delivery
from recitara.domain.report import ClipReport, Verdict
from recitara.domain.script import SegmentKind
from recitara.domain.settings import ProductionSettings
from recitara.ports import (
    Progress,
    Recogniser,
    SpeechEngine,
    SpeechRequest,
)
from recitara.render.cache import Anchor, ClipCache, StoredTake, take_key
from recitara.render.nuance import Nuance
from recitara.render.recording import LineRefusedError, Recorder, RenderError
from recitara.render.utterances import Utterance
from recitara.speechtext import Lexicon

_CONTEXT_CHARS = 200
_MOST_WORKERS = 8
_TAKE_SEED = 7919
_TAKE_PACES = (1.0, 0.95, 1.04, 0.91)
"""An engine that always gives the same answer has to be asked a little differently."""
_TAKE_ROUND = 0.012
"""Subtracted on every further round through the paces, so that no take comes back."""
_TAKE_ROUNDS = 5


@dataclass(frozen=True, slots=True)
class Take:
    """An utterance that has been spoken: dry, trimmed, not yet levelled."""

    utterance: Utterance
    audio: Path
    duration_s: float
    loudness_lufs: float
    anchors: tuple[Anchor, ...]
    report: ClipReport
    nuance: Nuance


class Performer:
    """Speaks the utterances of one chapter with one engine."""

    def __init__(
        self,
        chapter: Chapter,
        cast: Cast,
        settings: ProductionSettings,
        *,
        engine: SpeechEngine,
        recogniser: Recogniser | None,
        cache: ClipCache,
        lexicon: Lexicon | None,
    ) -> None:
        self._chapter = chapter
        self._cast = cast
        self._settings = settings
        self._engine = engine
        self._recorder = Recorder(engine, recogniser, settings)
        self._cache = cache
        self._lexicon = lexicon

    def perform_all(
        self,
        utterances: Sequence[Utterance],
        nuances: Sequence[Nuance],
        progress: Progress,
        *,
        time_words_of: Collection[str] = (),
    ) -> list[Take]:
        """Return a take for every utterance, in order.

        ``time_words_of`` names the utterances in which the moment of a word matters, so
        that a recogniser, if there is one, is asked for it.

        If the engine refuses a line, the others are still recorded and kept, so that the
        next run only has to do what is missing. The chapter as a whole then fails: one
        with a sentence missing must not look finished.
        """
        if not utterances:
            return []
        takes: dict[int, Take] = {}
        refused: list[tuple[Utterance, LineRefusedError]] = []
        total = len(utterances)
        progress.update("render", 0, total, "Preparing")
        workers = min(self._engine.info.capabilities.parallel_requests, _MOST_WORKERS)
        pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="speak")
        try:
            waiting: dict[Future[Take], int] = {}
            queue = iter(enumerate(zip(utterances, nuances, strict=True)))
            while True:
                # Only a few lines ahead, so that cancelling does not have to wait for more.
                while len(waiting) < workers and (job := next(queue, None)) is not None:
                    index, (utterance, nuance) = job
                    timed = utterance.id in time_words_of
                    waiting[pool.submit(self._perform, utterance, nuance, timed)] = index
                if not waiting:
                    break
                finished, _ = wait(waiting, return_when=FIRST_COMPLETED)
                for future in finished:
                    index = waiting.pop(future)
                    try:
                        takes[index] = future.result()
                    except LineRefusedError as error:
                        refused.append((utterances[index], error))
                    done = len(takes) + len(refused)
                    progress.update("render", done, total, self._excerpt(utterances[index]))
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
        if refused:
            raise self._incomplete(refused)
        return [takes[index] for index in range(total)]

    def _perform(self, utterance: Utterance, nuance: Nuance, time_words: bool) -> Take:
        """Return the best take of one utterance, from the cache if it is there."""
        written = self._chapter.slice(utterance.start, utterance.end)
        request = self._request(utterance, nuance, written)
        key = take_key(request, nuance, written)
        stored = self._usable(key, utterance, written)
        if stored is None:
            clip, record = self._recorder.record(utterance, written, request, nuance)
            stored = self._cache.store(key, clip, record)
        record = stored.record
        if time_words and not record.timed_by_ear:
            record = self._recorder.time_words(record, written, stored.clip)
            self._cache.update(key, record)
        return Take(
            utterance=utterance,
            audio=stored.audio,
            duration_s=record.report.duration_s,
            loudness_lufs=record.loudness_lufs,
            anchors=record.anchors,
            report=record.report.model_copy(
                update={
                    "utterance_id": utterance.id,
                    "segment_ids": utterance.segment_ids,
                    "speaker": utterance.speaker,
                    "take_id": stored.take_id,
                }
            ),
            nuance=nuance,
        )

    def _usable(self, key: str, utterance: Utterance, written: str) -> StoredTake | None:
        """Return the stored take unless the line should be recorded again."""
        stored = self._cache.load(key)
        if stored is None:
            return None
        if stored.record.checked_with != self._recorder.check_identity:
            again = self._recorder.judge(utterance, written, stored.clip)
            attempts = stored.record.report.attempts
            report = again.report.model_copy(update={"attempts": attempts})
            stored = replace(stored, record=again.model_copy(update={"report": report}))
            self._cache.update(key, stored.record)
        report = stored.record.report
        allowed = 1 + self._settings.validation.max_retries
        if report.verdict is Verdict.FAIL and report.attempts < allowed:
            return None
        return stored

    def _request(self, utterance: Utterance, nuance: Nuance, written: str) -> SpeechRequest:
        text = self._chapter.text
        return SpeechRequest(
            text=self._spoken(utterance, written),
            voice=casting.voice_for(
                self._cast,
                utterance.speaker,
                self._engine.info.id,
                chapter=self._chapter.index,
                paragraph=utterance.paragraph,
            ),
            delivery=self._delivery(utterance, nuance),
            language=self._settings.language,
            seed=self._settings.seed + _TAKE_SEED * utterance.take,
            previous_text=text[max(0, utterance.start - _CONTEXT_CHARS) : utterance.start].strip(),
            next_text=text[utterance.end : utterance.end + _CONTEXT_CHARS].strip(),
        )

    def _delivery(self, utterance: Utterance, nuance: Nuance) -> Delivery:
        pace = utterance.delivery.pace * nuance.tempo
        if self._engine.info.capabilities.deterministic:
            done, step = divmod(utterance.take, len(_TAKE_PACES))
            pace *= _TAKE_PACES[step] - _TAKE_ROUND * (done % _TAKE_ROUNDS)
        return utterance.delivery.model_copy(update={"pace": min(1.6, max(0.6, pace))})

    def _spoken(self, utterance: Utterance, written: str) -> str:
        return speechtext.to_spoken(
            written,
            language=self._settings.language,
            lexicon=self._lexicon,
            heading=utterance.kind is SegmentKind.HEADING,
        ).strip()

    def _excerpt(self, utterance: Utterance) -> str:
        words = self._chapter.slice(utterance.start, utterance.end).split()
        return " ".join(words[:8]) + (" …" if len(words) > 8 else "")

    def _incomplete(self, refused: list[tuple[Utterance, LineRefusedError]]) -> RenderError:
        first, error = refused[0]
        others = f" and {len(refused) - 1} more" if len(refused) > 1 else ""
        return RenderError(
            f"Chapter {self._chapter.index + 1} is not finished: the speech engine could not "
            f"say “{self._excerpt(first)}”{others}. {error} Everything else is recorded and "
            "will be reused when you try again."
        )
