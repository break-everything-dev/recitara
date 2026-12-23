"""The names and unusual words of a book: finding them, and what the user makes of them."""

import re
from contextlib import suppress
from itertools import pairwise

from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.contract.words import WordInfo
from recitara.domain.book import Book, Span
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.pronunciation import WORDS_SCHEMA_VERSION, UnusualWord, WordKind, WordList
from recitara.ports import (
    EngineUnavailableError,
    LanguageModel,
    LanguageModelError,
    Progress,
    SpeechEngine,
)
from recitara.project.folder import Project
from recitara.project.foretold import as_heard, ask_the_voice
from recitara.project.lexicon import sounds_from_user
from recitara.project.workspace import Workspace
from recitara.pronunciation.respelling import respelling
from recitara.pronunciation.sounds import is_readable, parse
from recitara.render.sentences import sentence_cuts, split_long

_SURE = 0.6
_LONGEST_SENTENCE = 240


class Words:
    """Use cases around ``words.json`` and the user's own pronunciations."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    # --- Finding -------------------------------------------------------------------------

    def look_for(
        self, project: Project, reader: LanguageModel | None, progress: Progress | None = None
    ) -> list[str]:
        """List the words of a book afresh and ask ``reader`` about them.

        Returns warnings. If the model cannot be reached the rules have to do: the analysis is
        done by then and must not be lost over a list of names.
        """
        warnings = []
        try:
            words = self._listed(project, reader, progress)
        except LanguageModelError as error:
            warnings.append(f"Nobody could be asked how the names are said. {error}")
            words = self._listed(project, None, progress)
        with project.changing():
            project.save_words(_kept(project.words(), words, asked=reader is not None))
        return warnings

    def ensure(self, project: Project) -> WordList:
        """Return the list; make it first if there is none, or one from an older version."""
        words = project.words()
        if words is None or words.schema_version < WORDS_SCHEMA_VERSION:
            self.look_for(project, None)
        return project.words() or WordList()

    def ask_the_voice(self, project: Project, engine: SpeechEngine) -> WordList:
        """Return the list, in which ``engine`` has noted how it reads what is left to it."""
        before = self.ensure(project)
        words = ask_the_voice(before, engine)
        if words is not before:
            with project.changing():
                # Asking takes a moment, in which the book may have been read again.
                if project.words() == before:
                    project.save_words(words)
        return words

    def _listed(
        self, project: Project, reader: LanguageModel | None, progress: Progress | None
    ) -> WordList:
        return self._ws.tools.list_words(
            project.book(),
            reader,
            cast=project.cast(),
            cache_dir=project.cache_dir / "analysis",
            progress=progress,
        )

    # --- For people ----------------------------------------------------------------------

    def all(self, project_id: str) -> list[WordInfo]:
        """Return the list, what most deserves an ear first: doubtful words that occur often."""
        project = self._ws.store.open(project_id)
        words = self._with_the_voice(project)
        listed, by_voice = {}, set()
        for word in words.words:
            listed[word.written], is_voice = as_heard(word, words, project.manifest().engine)
            by_voice |= {word.written} if is_voice else set()
        book, cast = project.book(), project.cast()
        for entry in cast.words if cast else ():
            known = listed.get(entry.written)
            if known is not None and (not entry.said.value or is_readable(entry.said.value)):
                listed[entry.written] = known.model_copy(
                    update={"said": entry.said, "respelling": _for_people(entry.said.value)}
                )
                by_voice.discard(entry.written)
        chosen = project.manifest().pronunciations
        for written, said in chosen.items():
            listed[written] = _by_user(listed.get(written) or _counted(written, book), said)
            by_voice.discard(written)
        return [
            _info(word, book, by_voice=word.written in by_voice)
            for word in sorted(listed.values(), key=_attention)
        ]

    def _with_the_voice(self, project: Project) -> WordList:
        """Return the list with what the voice makes of it, if there is a voice that can tell."""
        if engine_id := project.manifest().engine:
            with suppress(EngineUnavailableError), self._ws.borrow(engine_id) as engine:
                return self.ask_the_voice(project, engine)
        return self.ensure(project)

    def get(self, project_id: str, written: str) -> WordInfo:
        """Return one word."""
        found = next((word for word in self.all(project_id) if word.written == written), None)
        if found is None:
            raise NotFoundError(f"“{written}” is not on the list of names and unusual words.")
        return found

    def decide(self, project_id: str, written: str, said: str) -> WordInfo | None:
        """Have a word said as the user wants, or, if ``said`` is empty, forget that again.

        Returns the word as it is now, or ``None`` if it has left the list. Any word may be put
        on it, but it has to occur in the book.
        """
        written, said = written.strip(), said.strip()
        project = self._ws.store.open(project_id)
        if said and not _pattern(written).search(
            "\n".join(c.text for c in project.book().chapters)
        ):
            raise InvalidChangeError(f"“{written}” does not occur in this book.")
        if said.startswith("/") and not sounds_from_user(said):
            raise InvalidChangeError(
                f"{said} contains a sign that is no sound. Write it in syllables, with the "
                "stressed one in capitals: her-MY-uh-nee."
            )
        with project.changing() as changes:
            entries = {k: v for k, v in changes.manifest.pronunciations.items() if k != written}
            changes.set(pronunciations={**entries, written: said} if said else entries)
        return next((word for word in self.all(project_id) if word.written == written), None)


def sentence_at(book: Book, place: Span) -> str:
    """Return the sentence that contains ``place``, or of a very long one the clauses around it."""
    chapter = next(chapter for chapter in book.chapters if chapter.index == place.chapter)
    paragraph = next(p for p in chapter.paragraphs if p.start <= place.start < p.end)
    text = chapter.text[paragraph.start : paragraph.end]
    at = place.start - paragraph.start
    for begin, end in pairwise([0, *sentence_cuts(text), len(text)]):
        if begin <= at < end:
            for piece in split_long(text[begin:end], _LONGEST_SENTENCE):
                if begin <= at < begin + len(piece):
                    return " ".join(piece.split())
                begin += len(piece)
    return text[at:]


def _kept(before: WordList | None, found: WordList, *, asked: bool) -> WordList:
    """Do not let a reading by rule replace what a language model had said about a word."""
    if before is None or asked:
        return found
    known = {word.written: word for word in before.words}
    return found.model_copy(
        update={
            "words": tuple(
                word.model_copy(
                    update={"said": old.said, "respelling": old.respelling, "origin": old.origin}
                )
                if (old := known.get(word.written)) is not None
                and old.said.basis is not Basis.DEFAULT
                and old.said.confidence > word.said.confidence
                else word
                for word in found.words
            )
        }
    )


def _attention(word: UnusualWord) -> tuple[bool, float, str]:
    """Put first what is likely to be heard wrong most often, and last what the user decided.

    So a name of which we are fairly sure comes before a doubtful word if the book has it three
    hundred times: one look at it is worth more.
    """
    mistakes = (1 - word.said.confidence) * word.count
    return word.said.basis is Basis.USER, -mistakes, word.written.lower()


def _by_user(word: UnusualWord, said: str) -> UnusualWord:
    return word.model_copy(
        update={
            "said": Attributed(value=sounds_from_user(said), basis=Basis.USER, confidence=1),
            "respelling": said,
        }
    )


def _pattern(written: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(written)}(?!\w)", re.IGNORECASE)


def _counted(written: str, book: Book) -> UnusualWord:
    """Describe a word that only the user finds unusual."""
    places = [
        Span(chapter=chapter.index, start=match.start(), end=match.end())
        for chapter in book.chapters
        for match in _pattern(written).finditer(chapter.text)
    ]
    return UnusualWord(
        written=written,
        kind=WordKind.NAME if written[:1].isupper() else WordKind.WORD,
        said=Attributed(value=""),
        count=len(places),
        chapters=tuple(sorted({place.chapter for place in places})),
        first=places[0] if places else None,
    )


def _for_people(ipa: str) -> str:
    return respelling(parse(ipa)) if ipa else ""


def _info(word: UnusualWord, book: Book, *, by_voice: bool) -> WordInfo:
    letters_named = not word.said.value and word.said.basis is not Basis.USER
    return WordInfo(
        written=word.written,
        kind=word.kind,
        said="letter by letter" if letters_named else word.respelling,
        ipa=word.said.value,
        basis=word.said.basis,
        sure=word.said.confidence >= _SURE,
        reason=word.said.reason,
        quote=word.said.evidence[0].quote if word.said.evidence else "",
        by_voice=by_voice,
        origin=word.origin,
        count=word.count,
        first=word.first,
        sentence=sentence_at(book, word.first) if word.first else "",
    )
