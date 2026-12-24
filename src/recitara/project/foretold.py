"""How the voice will read the words that are left to it, as far as it can tell beforehand.

Our guess at a name may differ from what the voice makes of it, and only the voice's is heard. So
people see that one. And a voice that would name the letters is told our guess after all: a reader
may say a word wrongly but never spells it out.
"""

from recitara.domain.evidence import Attributed, Basis
from recitara.domain.pronunciation import UnusualWord, VoiceReadings, WordList
from recitara.ports import RecitaraError, SpeechEngine
from recitara.pronunciation.lettering import names_letters
from recitara.pronunciation.likeness import RIGHT, distance
from recitara.pronunciation.respelling import respelling
from recitara.pronunciation.sounds import is_readable, parse

_AGREED = 0.8
"""How sure we are of a word that the voice and we, asked apart, say alike."""
_DISPUTED = 0.4


def ask_the_voice(words: WordList, engine: SpeechEngine) -> WordList:
    """Note how ``engine`` would read what is left to it. Nothing fails if it cannot tell."""
    left = [word.written for word in words.words if _is_left(word)]
    known = words.voice
    if known and known.engine == engine.info.id and set(left) <= set(known.asked):
        return words
    try:
        said = dict(engine.foretell(left))
    except RecitaraError:
        return words
    readings = VoiceReadings(engine=engine.info.id, asked=tuple(left), said=said)
    return words.model_copy(update={"voice": readings})


def needs_our_guess(word: UnusualWord, words: WordList, engine: str) -> bool:
    """Whether a word is left to the voice, and the voice would name its letters."""
    said = _by(word, words, engine)
    return bool(said) and names_letters(word.written, parse(said))


def as_heard(word: UnusualWord, words: WordList, engine: str) -> tuple[UnusualWord, bool]:
    """Describe a word as the voice will say it, and say whether this is the voice's own way."""
    said = _by(word, words, engine)
    if not said:
        return word, False
    ours = word.said
    if needs_our_guess(word, words, engine):
        told = Attributed[str](
            value=ours.value,
            basis=Basis.INFERRED,
            confidence=min(ours.confidence, _DISPUTED),
            reason=f"The voice would name its letters, so it is told a guess. {ours.reason}",
        )
        return word.model_copy(update={"said": told}), False
    if distance(parse(said), parse(ours.value)) < RIGHT:
        sure = ours.model_copy(update={"confidence": max(ours.confidence, _AGREED)})
        return word.model_copy(update={"said": sure}), True
    doubtful = ours.model_copy(
        update={"value": said, "confidence": min(ours.confidence, _DISPUTED)}
    )
    return word.model_copy(update={"said": doubtful, "respelling": respelling(parse(said))}), True


def _is_left(word: UnusualWord) -> bool:
    return word.said.basis is Basis.DEFAULT and is_readable(word.said.value)


def _by(word: UnusualWord, words: WordList, engine: str) -> str:
    """Return the voice's reading of a word that is left to it, or ``""``."""
    if not words.voice or words.voice.engine != engine or not _is_left(word):
        return ""
    said = words.voice.said.get(word.written, "")
    return said if is_readable(said) else ""
