"""Greek and Russian words in an English book, spelt so that an English voice can say them.

Classics quote Homer in the original. Engines that do not know the letters drop the word or
spell out character codes ("letter one f zero zero"), so the word is respelt by sound first.
"""

import re
import unicodedata

from recitara.tts.clips import SpeechError

_GREEK = (
    "α a β b γ g δ d ε e ζ z η e θ th ι i κ k λ l μ m ν n ξ x "
    "ο o π p ρ r σ s ς s τ t υ y φ ph χ ch ψ ps ω o"
)
_CYRILLIC = (
    "а a б b в v г g д d е e ж zh з z и i й y к k л l м m н n о o п p р r с s т t у u ф f х kh "
    "ц ts ч ch ш sh щ shch ъ _ ы y ь _ э e ю yu я ya ё yo і i ї yi є ye ґ g"
)
_PAIRS = f"{_GREEK} {_CYRILLIC}".split()
_SOUNDS = {
    letter: sound.strip("_") for letter, sound in zip(_PAIRS[::2], _PAIRS[1::2], strict=True)
}
_NATIVE = {"el", "grc", "ru", "uk", "be", "bg", "sr", "mk", "kk", "ky", "mn", "tt"}
"""Languages written in these letters. A voice that reads them needs no help."""
_ROUGH_BREATHING = "\u0314"  # the ancient Greek sign for a leading h
_FOREIGN = re.compile(r"[\u0370-\u03ff\u0400-\u052f\u1f00-\u1fff][\u0300-\u036f]*")

_ASCII = str.maketrans(
    {
        "Æ": "Ae", "æ": "ae", "Œ": "Oe", "œ": "oe", "ß": "ss", "Ø": "O", "ø": "o", "Ð": "Th",
        "ð": "th", "Þ": "Th", "þ": "th", "Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "ı": "i",
        "‘": "'", "’": "'", "‚": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
        "–": "-", "—": " - ", "…": "...",
    }
)  # fmt: skip


def respell_foreign_letters(text: str, language: str) -> str:
    """Write Greek and Cyrillic letters in Latin ones: ``ἀγάπη`` becomes ``agape``."""
    if language in _NATIVE or not _FOREIGN.search(text):
        return text
    return unicodedata.normalize("NFC", _FOREIGN.sub(_respell, unicodedata.normalize("NFD", text)))


def _respell(match: re.Match[str]) -> str:
    letter, marks = match[0][0], match[0][1:]
    sound = _SOUNDS.get(letter.lower(), "")
    if _ROUGH_BREATHING in marks and letter.lower() != "ρ":
        sound = f"h{sound}"
    return sound.capitalize() if letter.isupper() else sound


def to_ascii(text: str, engine: str) -> str:
    """Fold accents and typographic signs for an engine that knows only plain letters."""
    require_latin(text, engine)
    return _folded(text).encode("ascii", "ignore").decode()


def require_latin(text: str, engine: str) -> None:
    """Refuse text with letters that ``engine`` would skip without a sound."""
    for word in _folded(text).split():
        if any(letter.isalpha() and not letter.isascii() for letter in word):
            raise SpeechError(
                f"{engine} reads Latin letters only and would leave out “{word}”. "
                "Choose another speech engine for this book."
            )


def _folded(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.translate(_ASCII))
    return "".join(letter for letter in decomposed if not unicodedata.combining(letter))
