"""Spells a sound the way an English reader would read it back, for engines that take only text.

A respelling for people ('her-MY-uh-nee') is not good for them: capitals are shouted or spelt
out, and hyphens become pauses. They get 'hermyuhnee'.
"""

from functools import lru_cache

from recitara.pronunciation.respelling import syllable_letters
from recitara.pronunciation.sounds import SPACE, parse, words_of
from recitara.pronunciation.syllables import syllables


@lru_cache(maxsize=4096)
def plain_spelling(ipa: str) -> str:
    """Return one plain word for the sounds."""
    return SPACE.join(
        "".join(syllable_letters(part) for part in syllables(word)) for word in words_of(parse(ipa))
    )
