"""Noises that people write down: 'Shh', 'Brrr', 'Pfft', 'Aaargh', and words drawn out in speech.

Everybody writes them differently and nobody reads them letter by letter. Engines do.
"""

import re

from recitara.pronunciation.known import is_common, is_known
from recitara.pronunciation.sounds import Phones, parse

_NOISES = tuple(
    (re.compile(pattern), ipa)
    for pattern, ipa in (
        # Voices cannot hold a consonant: “Shh!” said Ann was heard as "She said Ann" with all
        # five that were tried, and as "Shush" with this vowel.
        (r"s*h{2,}|s+h+", "ʃʌʃ"),
        (r"h+m+", "həm"),
        (r"h+r?m+(?:ph|pf)+", "həmf"),
        (r"h+u+m+ph+", "hʌmf"),
        (r"m{2,}", "əm"),
        (r"mm+-?h+m+", "əmˈhəm"),
        (r"u+h+-?h+u+h+", "ʌˈhʌ"),
        (r"u+h+-?u+h+", "ˈʌʌ"),
        # With "pəft" it was heard as "Perfect", with "psət" as "Set", without a vowel as nothing.
        (r"p+f+t*", "pʌft"),
        (r"p+s+t+", "pəst"),
        (r"h+s+t+", "hɪst"),
        (r"s{3,}|s{2,}t+", "səst"),
        (r"t+s*k+", "tɪsk"),
        (r"t+c+h+", "tʃə"),
        (r"b+r{2,}h*", "bɜːr"),
        (r"g+r+h*", "ɡɜːr"),
        (r"z{2,}", "zəz"),
        (r"u+g+h+", "ʌɡ"),
        (r"u+r+g+h+", "ɜːrɡ"),
        (r"a{2,}r+g+h*|a+r+g+h+", "ɑːrɡ"),
        (r"a+h{2,}|a{2,}h+|a{3,}", "ɑː"),
        (r"o{2,}h+|o{3,}", "uː"),
        (r"o+h{2,}", "oʊ"),
        (r"e{2,}k+|e+k{2,}", "iːk"),
        (r"e{2,}w+|e+w{2,}", "ˈiːuː"),
        (r"e+r{2,}", "ɜːr"),
        (r"y+e*o+w+c*h*", "jaʊ"),
        (r"a+c+h+o{2,}", "əˈtʃuː"),
        (r"a+t+i+s+h+o{2,}", "əˈtɪʃuː"),
        (r"h+a+r+r+u+m+ph+", "həˈrʌmf"),
        (r"b+l+e+h+", "blɛ"),
        (r"m+e+h+", "mɛ"),
        (r"h+u+h+", "hʌ"),
        (r"o+i+", "ɔɪ"),
        (r"(?:ha){2,}h*", "hɑːˈhɑː"),
        (r"(?:he){2,}h*", "hiːˈhiː"),
        (r"(?:ho){3,}", "ˌhoʊhoʊˈhoʊ"),
        (r"a+i+e{2,}", "aɪˈiː"),
    )
)
_DRAWN_OUT = re.compile(r"(.)\1{2,}")


def noise(word: str) -> Phones | None:
    """Return the sound of a written noise, or ``None`` if the word is not one.

    What the dictionary knows is no noise, unless letters are repeated in a way no word has.
    """
    lowered = word.lower()
    if is_common(lowered):
        return None
    for pattern, ipa in _NOISES:
        if pattern.fullmatch(lowered):
            return parse(ipa)
    return None


def drawn_out(word: str) -> str | None:
    """Return the word that somebody stretches: 'sooo' is 'so', 'pleeease' is 'please'."""
    lowered = word.lower()
    if not _DRAWN_OUT.search(lowered):
        return None
    for replacement in (r"\1", r"\1\1"):
        plain = _DRAWN_OUT.sub(replacement, lowered)
        if is_common(plain):
            return plain
    plain = _DRAWN_OUT.sub(r"\1", lowered)
    return plain if is_known(plain) else None
