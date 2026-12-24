"""Puts together what a production knows about the sound of words.

Whoever knows best decides: the user, then an earlier book of the series, then what this book's
own list says (``words.json``). Words of which the list says that voices manage by themselves are
not handed on: telling an engine what it knows helps nobody.
"""

from collections.abc import Mapping

from pydantic import JsonValue

from recitara.domain.book import Chapter
from recitara.domain.cast import Cast, SeriesWord
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.pronunciation import WordKind, WordList
from recitara.project.foretold import needs_our_guess
from recitara.project.manifest import Manifest
from recitara.pronunciation.respelling import read_respelling
from recitara.pronunciation.sounds import UnreadableSoundsError, is_readable, parse, to_ipa
from recitara.speechtext import Lexicon, PlacedSound
from recitara.speechtext.pronunciation import respell
from recitara.speechtext.typography import tidy


def sounds_from_user(said: str) -> str:
    """Return the phonetic script of what a user typed, or ``""`` if it is a word of their own.

    '/ʃɪˈvɔːn/' is phonetic script and 'shi-VAWN' follows our key. 'Shivawn' is neither: it takes
    the word's place in the text, and the voice reads it as it would any other word.
    """
    text = said.strip()
    if len(text) > 2 and text[0] + text[-1] in ("//", "[]"):
        try:
            return to_ipa(parse(text))
        except UnreadableSoundsError:
            return ""
    phones = read_respelling(text)
    return to_ipa(phones) if phones else ""


def lexicon_for(manifest: Manifest, cast: Cast | None, words: WordList | None) -> Lexicon:
    """Return everything the voices of a production are told."""
    from_user = {k: (v, sounds_from_user(v)) for k, v in manifest.pronunciations.items()}
    own = {written: ipa for written, (_, ipa) in from_user.items() if ipa}
    return Lexicon(
        entries={written: said for written, (said, ipa) in from_user.items() if not ipa},
        sounds={**_known(manifest, cast, words), **own},
        places=_places(words),
    )


def audible_in(
    chapter: Chapter, manifest: Manifest, cast: Cast | None, words: WordList | None
) -> dict[str, JsonValue]:
    """Return what of all this can be heard in one chapter, for its fingerprint.

    Parts that are empty are left out, so that chapters without such words stay current.
    """
    where = {word.written: word.chapters for word in words.words} if words else {}
    text = tidy(chapter.text)
    lowered = text.lower()

    def occurs(written: str) -> bool:
        if written in where:
            return chapter.index in where[written]
        # The first test is quick and rules out nearly all of them.
        return written.lower() in lowered and respell(text, {written: ""}) != text

    heard: dict[str, JsonValue] = {
        "pronunciations": {w: said for w, said in manifest.pronunciations.items() if occurs(w)}
    }
    if sounds := {w: ipa for w, ipa in _known(manifest, cast, words).items() if occurs(w)}:
        heard["sounds"] = dict(sounds)
    if places := {str(p.start): p.ipa for p in _places(words) if p.chapter == chapter.index}:
        heard["places"] = dict(places)
    return heard


def _known(manifest: Manifest, cast: Cast | None, words: WordList | None) -> Mapping[str, str]:
    """Return the sounds that the user did not decide.

    A cast from somebody else, or a file edited by hand, may hold what is no phonetic script. No
    book fails for that: the voice then reads the word as it stands.
    """
    listed = {
        word.written: word.said.value
        for word in (words.words if words else ())
        if (word.said.basis is not Basis.DEFAULT and is_readable(word.said.value))
        or needs_our_guess(word, words or WordList(), manifest.engine)
    }
    series = {
        word.written: word.said.value
        for word in (cast.words if cast else ())
        if is_readable(word.said.value)
    }
    return {
        written: ipa
        for written, ipa in {**listed, **series}.items()
        if written not in manifest.pronunciations
    }


def _places(words: WordList | None) -> tuple[PlacedSound, ...]:
    return tuple(
        PlacedSound(
            chapter=one.span.chapter, start=one.span.start, written=one.written, ipa=one.said.value
        )
        for one in (words.readings if words else ())
        if is_readable(one.said.value)
    )


def for_the_next_book(
    manifest: Manifest, cast: Cast, words: WordList | None
) -> tuple[SeriesWord, ...]:
    """Return the words whose sound the next book of the series should keep, the user's first.

    Noises and dialect are the same in every book and not worth carrying. Names are, and so is
    everything that the user decided.
    """
    listed = {word.written: word for word in (words.words if words else ())}
    kept = {word.written: word for word in cast.words}
    for written, word in listed.items():
        if word.kind is WordKind.NAME and word.said.value and word.said.basis is not Basis.DEFAULT:
            kept.setdefault(written, SeriesWord(written=written, said=_without_places(word.said)))
    for written, said in manifest.pronunciations.items():
        if ipa := sounds_from_user(said):
            kept[written] = SeriesWord(
                written=written,
                said=Attributed(value=ipa, basis=Basis.USER, confidence=1, reason="Set by hand."),
            )
    return tuple(kept.values())


def _without_places(said: Attributed[str]) -> Attributed[str]:
    """Drop the quotations: they point into a book that the next project does not have."""
    return said.model_copy(update={"evidence": ()})
