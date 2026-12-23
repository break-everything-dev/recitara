"""Recognises letters that were named on purpose, however the recogniser writes them down.

'V, G, V, O, K' comes back as 'VGVOK', 'V.G.V.O.K.' or 'V-G-V-O-K', 'Ps' as "P's", and 'I w-w-won't'
as "I won't". All of that is right, so it is given the form that the line has.
"""

import re
from functools import lru_cache

from recitara.pronunciation.lettering import Letters, letters_in
from recitara.pronunciation.suggesting import plain_letters
from recitara.speechtext import stammers, to_spoken

_NUMBER = re.compile(r"\b\d{1,2}(?=[A-Z]\W?s\b)")
_BETWEEN = r"[\s.,\-–—'’]*"


def as_the_line_has_it(line: str, transcript: str) -> str:
    """Write the letters of ``line`` in the transcript as they stand in the line."""
    if any(True for _ in stammers(line)):
        for stammer in reversed([*stammers(transcript)]):
            transcript = transcript[: stammer.start] + stammer.word + transcript[stammer.end :]
    # 'Three Bs' may come back as '3B's'.
    transcript = _NUMBER.sub(lambda match: f"{to_spoken(match[0])} ", transcript)
    at = 0
    for letters in letters_in(line):
        if len(letters.names) == 1 and not letters.ending:
            continue
        found = _find(letters, transcript, at)
        if found is not None:
            written = line[letters.start : letters.end]
            transcript = transcript[: found.start()] + written + transcript[found.end() :]
            at = found.start() + len(written)
    return transcript


def _find(letters: Letters, transcript: str, at: int) -> re.Match[str] | None:
    pattern = _BETWEEN.join(_signs(letter) for letter in letters.names)
    if letters.ending:
        pattern += "(?:['’]?s|['’]S)"  # 'PS' is what the two letters look like.
    for match in re.finditer(rf"(?<!\w){pattern}(?!\w)", transcript[at:]):
        whole = re.compile(rf"(?<!\w){pattern}(?!\w)").match(transcript, at + match.start())
        if whole is not None and _are_letters(letters, whole[0]):
            return whole
    return None


def _are_letters(letters: Letters, heard: str) -> bool:
    """Whether these are letters and no word: 'CAT', 'C-a-t' and "p's", but not 'cat' or 'ps'."""
    named = heard[:-1] if letters.ending else heard
    if named.rstrip("'’").isupper():
        return True
    divided = re.findall(r"[^\W\d_]+", named)
    return len(divided) == len(letters.names) and (len(divided) > 1 or named[-1] in "'’")


@lru_cache(maxsize=32)
def _signs(letter: str) -> str:
    """Return a pattern for a letter, small or capital, with any accent."""
    accented = [chr(code) for code in range(0xC0, 0x180) if plain_letters(chr(code)) == letter]
    return f"[{letter}{letter.upper()}{''.join(accented)}]"
