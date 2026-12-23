"""The Kokoro network itself: phonemes and a style in, sound and the time of each phoneme out."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from recitara.domain.clip import Samples
from recitara.tts.marked import without_fences
from recitara.tts.memory import open_model

SAMPLE_RATE = 24000
_LONGEST = 510
"""Phonemes in one go; the size of the network's input."""
_FRAME = SAMPLE_RATE // 100
_LEEWAY = _FRAME
_SOFT_START = 6 * _FRAME
_FADE = _FRAME + _FRAME // 4
_STAND_INS = ("Zobvo", "Obvozo")
"""Words of no language that eSpeak always says the same way: one before a consonant, one before
a vowel."""
_VOWEL_SIGNS = frozenset("aeiouæɐɑɒɔəɚɛɜɪʊʌ")
_LATE = 3
"""The model counts this many of its steps (75 ms) before the sound sets in."""
"""How far past its nominal time a sound may reach."""


@dataclass(frozen=True, slots=True)
class Spoken:
    """Speech, with the sample at which each phoneme starts and, at the end, stops."""

    samples: Samples
    starts: np.ndarray


class KokoroModel:
    """Loads the network once. Not thread-safe."""

    def __init__(self, network: Path, voices: Path) -> None:
        from kokoro_onnx import Kokoro

        self._session = open_model(network)
        self._parts: Any = Kokoro.from_session(self._session, str(voices))

    def voices(self) -> list[str]:
        """Names of the ready-made styles."""
        return list(self._parts.get_voices())

    def style(self, voice: str) -> Samples:
        """The style table of a voice: one vector for each number of phonemes."""
        return np.asarray(self._parts.get_voice_style(voice), dtype=np.float32)

    def phonemes(self, text: str, dialect: str) -> str:
        """How ``text`` is pronounced, without anything the network does not know.

        Fenced phonemes in the text (``recitara.tts.marked``) are taken over as they are.
        """
        said = phonemes_around(text, lambda words: self._from_letters(words, dialect))
        return " ".join(self._parts.tokenizer.known(said).split())

    def _from_letters(self, text: str, dialect: str) -> str:
        return str(self._parts.tokenizer.phonemize(text, dialect))

    def speak(self, phonemes: str, style: Samples, speed: float) -> Spoken:
        """Say up to 510 phonemes."""
        tokens = self._parts.tokenizer.tokenize(phonemes)
        sound, lengths = self._session.run(
            None,
            {
                "input_ids": np.array([[0, *tokens, 0]], dtype=np.int64),
                "style": style[min(max(len(tokens), 1), len(style)) - 1].reshape(1, -1),
                "speed": np.array([speed], dtype=np.float32),
            },
        )
        samples = np.asarray(sound, dtype=np.float32).ravel()
        ends = np.cumsum(np.asarray(lengths, dtype=np.float64).ravel())
        begins = np.maximum(0, ends[:-1] - _LATE)
        starts = np.round(begins * len(samples) / ends[-1]).astype(int)
        return Spoken(samples, starts)

    def split(self, phonemes: str) -> list[str]:
        """Divide what is too long for one go, between sentences or clauses if possible."""
        from kokoro_onnx.chunker import split_phonemes

        return list(split_phonemes(phonemes, _LONGEST))

    def fits(self, phonemes: str) -> bool:
        """Whether it can be said in one go."""
        return len(phonemes) <= _LONGEST


def phonemes_around(text: str, from_letters: Callable[[str], str]) -> str:
    """Return the phonemes of ``text``, in which some words are given as phonemes already.

    What is around a word decides how its neighbours are said: 'the' differs before 'Eloi' and
    before 'Morlock'. So an invented word takes the place of each one, and its phonemes are found
    again in the result. Should some have been lost, the text is said stretch by stretch.
    """
    given: list[str] = []

    def stand_in(sounds: str) -> str:
        given.append(sounds)
        opens = sounds.lstrip("ˈˌ")[:1] in _VOWEL_SIGNS
        return _STAND_INS[opens]

    whole = without_fences(text, stand_in)
    if not given:
        return from_letters(whole)
    signs = [re.escape(re.sub("[ˈˌ]", "", from_letters(word))) for word in _STAND_INS]
    marks = ["[ˈˌ]?".join(re.findall(r"\\.|.", sign)) for sign in signs]
    parts = re.split(f"[ˈˌ]?(?:{'|'.join(marks)})", from_letters(whole))
    if len(parts) != len(given) + 1:
        spoken = [
            stretch[1:-1] if stretch.startswith("\ue000") else from_letters(stretch)
            for stretch in re.split("(\ue000[^\ue001]*\ue001)", text)
            if stretch.strip()
        ]
        return " ".join(spoken)
    return parts[0] + "".join(
        sounds + after for sounds, after in zip(given, parts[1:], strict=True)
    )


def cut_out(spoken: Spoken, first: int, last: int) -> Samples:
    """Return the sound of the phonemes ``first`` to ``last``, cut in the silences around them.

    The phonemes right before and after them have to be spaces, or not exist.
    """
    starts, sound = spoken.starts, spoken.samples
    begin, end = 0, len(sound)
    runs_in = False
    if first > 0:
        quiet, runs_in = _quiet_moments(sound, starts[max(0, first - 2)], starts[first])
        # The "sh" of "she" and the "h" of "he" are as quiet as a pause, so keep some of it.
        begin = quiet[-1] if runs_in else max(_start_of_last_pause(quiet), quiet[-1] - _SOFT_START)
    if last + 2 < len(starts):
        # The first quiet moment, not the quietest: a breath for the next words may follow.
        end = _quiet_moments(sound, starts[last], starts[last + 2])[0][0]
    line = sound[begin:end]
    if runs_in:
        line = line.copy()
        ramp = min(_FADE, len(line))
        line[:ramp] *= np.linspace(0, 1, ramp, dtype=np.float32)
    return line


def _start_of_last_pause(quiet: list[int]) -> int:
    """Return where the last unbroken run of quiet moments begins."""
    begin = quiet[-1]
    for moment in reversed(quiet[:-1]):
        if begin - moment > _FRAME:
            break
        begin = moment
    return begin


def _quiet_moments(sound: Samples, start: int, end: int) -> tuple[list[int], bool]:
    """Return the places between two moments at which a cut is not heard, at least one.

    Also says whether the words run into each other: “No,” he said is often spoken without any
    pause. Then only the very quietest places will do, or the "o" of "no" is heard before "he".
    """
    start = max(0, start - _LEEWAY)
    window = sound[start : end + _LEEWAY]
    count = len(window) // _FRAME
    if count == 0:
        return [start], False
    levels = np.sqrt(np.mean(np.square(window[: count * _FRAME]).reshape(count, _FRAME), axis=1))
    lowest, silence = float(levels.min()), 0.01 * float(np.max(np.abs(sound)))
    runs_in = lowest > silence
    quiet = levels <= (1.25 * lowest if runs_in else max(4 * lowest, silence))
    moments = [int(start + (number + 0.5) * _FRAME) for number in np.flatnonzero(quiet)]
    return moments, runs_in
