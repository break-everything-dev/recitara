"""Spells a sound the way an English reader would read it back, for engines that take only text.

Capitals, which show people the stress, are bad for them: they get spelt out. Hyphens are good:
without them it is a new word that they do not know either. Measured with Pocket TTS on 16 words,
2.6 sounds of each were wrong as the book writes it, 1.6 in 'her-MY-uh-nee', 1.0 in 'hermyuhnee'
and 0.7 in 'her-my-uh-nee'.
"""

from functools import lru_cache

from recitara.pronunciation.respelling import syllable_letters
from recitara.pronunciation.sounds import SPACE, parse, words_of
from recitara.pronunciation.syllables import syllables


@lru_cache(maxsize=4096)
def plain_spelling(ipa: str) -> str:
    """Return the sounds in plain small letters, syllable by syllable."""
    phones = parse(ipa)
    once = [p for p, before in zip(phones, (None, *phones), strict=False) if p != before]
    return SPACE.join(
        "-".join(syllable_letters(part) for part in syllables(word, closed=True))
        for word in words_of(once)
    )
