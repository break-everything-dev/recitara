"""What the clock knows and the transcript does not.

A recogniser is a language model at heart. It may leave out a phrase that was said twice,
because nobody writes like that, and it may talk on after the voice has stopped. Both show
when its words are laid over the sound: a hidden phrase makes a small word last a second, and
invented words last no time at all.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

import numpy as np
import numpy.typing as npt

from recitara.domain.clip import AudioClip
from recitara.ports import HeardWord
from recitara.speechtext import to_spoken, to_words
from recitara.validation.audibility import FRAME_S, frame_levels

_VOICE_BELOW_LOUDEST_DB = 30.0
"""Stricter than the limit for silence: breath and the echo of a word are not voice."""

_SHORTEST_WORD_S = 0.08
_FASTEST_WORDS_S = 0.07
"""Per word. Nobody speaks fourteen words a second."""

_DRAWN_OUT_ENDING_S = 0.9
_UNEXPLAINED_S = 0.75
_UNEXPLAINED_LETTERS = 12.0
_ENOUGH_WORDS = 4
"""Fewer do not tell how fast somebody speaks."""


@dataclass(frozen=True, slots=True)
class Listening:
    """Recognised words, laid over the sound they were recognised in."""

    words: tuple[HeardWord, ...]
    voiced: npt.NDArray[np.bool_]

    @property
    def text(self) -> str:
        """The transcript."""
        return " ".join(word.text for word in self.words)

    @property
    def confidence(self) -> dict[str, float]:
        """How sure the recogniser was of each comparable word, at its least sure."""
        sure: dict[str, float] = {}
        for heard in self.words:
            for word in to_words(heard.text):
                sure[word] = min(heard.confidence, sure.get(word, 1.0))
        return sure

    def without_last(self, count: int) -> "Listening":
        """Return the same without the words that make up the last ``count`` comparable ones."""
        words = list(self.words)
        while words and count > 0:
            count -= len(to_words(words.pop().text))
        return Listening(tuple(words), self.voiced)

    def is_impossibly_fast(self, count: int) -> bool:
        """Whether the last ``count`` words came faster than anybody can speak."""
        kept = len(self.without_last(count).words)
        if kept == len(self.words):
            return False
        span = self.words[-1].end_s - self.words[kept].start_s
        return span < _FASTEST_WORDS_S * (len(self.words) - kept)

    def hidden_speech(self) -> int | None:
        """Return the index of a word that must hide something, or ``None``.

        Either the voice goes on long after the last word, or a word contains far more voice
        than its letters can account for at the speed of the rest.
        """
        if not self.words:
            return None
        if self._voice_between(self.words[-1].end_s, np.inf) > _DRAWN_OUT_ENDING_S:
            return len(self.words) - 1
        if len(self.words) < _ENOUGH_WORDS:
            return None
        letters = [max(1, len(re.findall(r"\w", to_spoken(word.text)))) for word in self.words]
        voice = [self._voice_between(word.start_s, word.end_s) for word in self.words]
        per_letter = max(FRAME_S, median(v / n for v, n in zip(voice, letters, strict=True)))
        for index, (seconds, count) in enumerate(zip(voice, letters, strict=True)):
            surplus = seconds - count * per_letter
            if surplus > _UNEXPLAINED_S and surplus > _UNEXPLAINED_LETTERS * per_letter:
                return index
        return None

    def _voice_between(self, start_s: float, end_s: float) -> float:
        end = len(self.voiced) if np.isinf(end_s) else int(end_s / FRAME_S)
        return float(self.voiced[int(start_s / FRAME_S) : end].sum()) * FRAME_S

    def without_epilogue(self) -> "Listening":
        """Drop words that were 'heard' after the voice had already stopped."""
        words = list(self.words)
        while words and self._voice_between(words[-1].start_s, np.inf) < _SHORTEST_WORD_S:
            words.pop()
        return Listening(tuple(words), self.voiced)


def listen(clip: AudioClip, words: Sequence[HeardWord]) -> Listening:
    """Lay ``words`` over ``clip`` and drop those that nobody can have said."""
    samples = clip.samples if clip.samples.ndim == 1 else clip.samples.mean(axis=1)
    levels = frame_levels(samples - samples.mean(), clip.sample_rate)
    voiced = levels > levels.max(initial=-np.inf) - _VOICE_BELOW_LOUDEST_DB
    return Listening(tuple(words), voiced).without_epilogue()
