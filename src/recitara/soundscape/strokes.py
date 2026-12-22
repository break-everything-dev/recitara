"""How often a clock or bell strikes.

"The clock struck twelve" is one of the commonest sounds in fiction, and listeners count.
"""

import re

import numpy as np

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples

USUAL = 3
"""Strokes when nobody says how many: enough to be heard as striking, not as a mishap."""

_WORDS = {
    **dict.fromkeys(("midnight", "noon", "midday"), 12),
    **{"twice": 2, "thrice": 3},
    **{
        word: number
        for number, word in enumerate(
            [
                "one",
                "two",
                "three",
                "four",
                "five",
                "six",
                "seven",
                "eight",
                "nine",
                "ten",
                "eleven",
                "twelve",
            ],
            start=1,
        )
    },
}
_STRIKING = re.compile(r"\b(?:str[iou]c?k\w*|toll\w*|chim\w*|r[aiu]ng\w*|peal\w*|clocks?|bells?)\b")
_JUST_ONE = re.compile(
    r"\b(?:half|quarter|once)\b"
    r"|\b(?:one|single)(?: \w+)? (?:stroke|toll|chime|strike|peal|ring|note)\b"
)
_NUMBER = re.compile(rf"\b(?:{'|'.join(_WORDS)}|\d{{1,2}})\b(?! (?:of|after|by)\b)")


def strokes_in(description: str) -> int | None:
    """Return how many strokes a description asks for, or None if it does not say.

    The half hour and the quarters get a single stroke, as on most house clocks.
    """
    text = description.lower()
    if not _STRIKING.search(text):
        return None
    if _JUST_ONE.search(text):
        return 1
    numbers = [_WORDS.get(word) or int(word) for word in _NUMBER.findall(text)]
    # The largest, because "a clock strikes twelve" and "one clock strikes twelve" agree.
    return max((number for number in numbers if 1 <= number <= 12), default=None)


def struck(stroke: Samples, count: int, *, every_s: float, seed: int = 0) -> Samples:
    """Repeat a single stroke, each ringing on under the next, as hammer and bell do."""
    rng = np.random.default_rng(seed)
    gap = round(every_s * RATE)
    result = np.zeros((gap * (count - 1) + len(stroke), stroke.shape[1]), np.float32)
    for index in range(count):
        # Clockwork is regular but not perfect.
        late = int(rng.uniform(0, 0.012) * RATE) if 0 < index < count - 1 else 0
        start = index * gap + late
        result[start : start + len(stroke)] += stroke * np.float32(rng.uniform(0.92, 1.0))
    return result
