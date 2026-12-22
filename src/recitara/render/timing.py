"""Works out when each word of a take is spoken."""

from collections.abc import Sequence
from difflib import SequenceMatcher

import numpy as np

from recitara import speechtext
from recitara.audio.activity import find_gaps
from recitara.domain.clip import AudioClip
from recitara.ports import HeardWord, Recogniser
from recitara.render.cache import Anchor

_ENOUGH_WORDS = 0.6
"""Share of words that must be recognised before the recogniser's times are used."""
_LETTER = 1.0
_SPACE = 0.4
_PAUSE_WEIGHT = {",": 2.5, ";": 5.0, ":": 5.0, "—": 4.0, "–": 3.0, ".": 7.0, "!": 7.0, "?": 7.0}


class OverhearingRecogniser:
    """Passes everything through and remembers what was heard last.

    Checking a take already recognises every word with its time. Listening in saves doing
    that twice to find the moment of a sound cue.
    """

    def __init__(self, recogniser: Recogniser) -> None:
        self._recogniser = recogniser
        self.heard: tuple[HeardWord, ...] = ()

    @property
    def name(self) -> str:
        """The name of the recogniser behind this one."""
        return self._recogniser.name

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> Sequence[HeardWord]:
        """Recognise ``clip`` and keep a copy of the answer."""
        self.heard = tuple(self._recogniser.transcribe(clip, language=language))
        return self.heard


def anchors_for(
    text: str, clip: AudioClip, heard: Sequence[HeardWord], language: str
) -> tuple[Anchor, ...]:
    """Return points that tie characters of ``text`` to moments of ``clip``."""
    return _from_words(text, clip, heard, language) or _from_length(text, clip)


def time_at(anchors: Sequence[Anchor], offset: int) -> float:
    """Return when the character at ``offset`` is spoken, in seconds of the take."""
    if not anchors:
        return 0.0
    return float(np.interp(offset, [a.offset for a in anchors], [a.time_s for a in anchors]))


def _from_words(
    text: str, clip: AudioClip, heard: Sequence[HeardWord], language: str
) -> tuple[Anchor, ...]:
    page: list[str] = []
    places: list[tuple[int, int]] = []
    position = 0
    for token in text.split():
        start = text.index(token, position)
        position = start + len(token)
        for word in speechtext.to_words(token, language=language):
            page.append(word)
            places.append((start, position))
    spoken: list[str] = []
    times: list[tuple[float, float]] = []
    for one in heard:
        for word in speechtext.to_words(one.text, language=language):
            spoken.append(word)
            times.append((one.start_s, one.end_s))
    matcher = SequenceMatcher(None, page, spoken, autojunk=False)
    pairs = [
        (block.a + i, block.b + i)
        for block in matcher.get_matching_blocks()
        for i in range(block.size)
    ]
    if not page or len(pairs) < _ENOUGH_WORDS * len(page):
        return ()
    points = {0: 0.0}
    latest = 0.0
    for on_page, in_clip in pairs:
        for offset, time in zip(places[on_page], times[in_clip], strict=True):
            latest = max(latest, min(time, clip.duration_s))
            points[offset] = max(points.get(offset, 0.0), latest)
    points[len(text)] = clip.duration_s
    return tuple(Anchor(offset=o, time_s=t) for o, t in sorted(points.items()))


def _from_length(text: str, clip: AudioClip) -> tuple[Anchor, ...]:
    """Assume that every letter takes the same time and punctuation takes some more.

    The longest silences in the clip are matched to the strongest punctuation marks, which
    keeps the estimate from drifting over a long sentence.
    """
    weights = np.array([_weight(c) for c in text.rstrip()] or [1.0])
    ends = np.concatenate([[0.0], np.cumsum(weights)]) / weights.sum()
    guess = ends * clip.duration_s
    gaps = find_gaps(clip, shortest_s=0.12)
    marks = [i for i, c in enumerate(text.rstrip()) if c in _PAUSE_WEIGHT and i < len(weights) - 2]
    points = {0: 0.0, len(text): clip.duration_s}
    for mark in marks:
        near = min(gaps, key=lambda g: abs(g.start_s - guess[mark]), default=None)
        if near is not None and abs(near.start_s - guess[mark]) < 0.12 * clip.duration_s + 0.1:
            points.setdefault(mark, near.start_s)
            points.setdefault(mark + 1, near.end_s)
    steady: list[Anchor] = []
    for offset, time in sorted(points.items()):
        if not steady or time >= steady[-1].time_s:
            steady.append(Anchor(offset=offset, time_s=time))
    return tuple(steady)


def _weight(character: str) -> float:
    if character.isalnum():
        return _LETTER
    return _PAUSE_WEIGHT.get(character, _SPACE)
