"""The names and unusual words of a book: finding them and working out how they are said."""

from recitara.domain.evidence import Basis
from recitara.domain.pronunciation import WordList
from recitara.ports import LanguageModel, LanguageModelError, Progress
from recitara.project.folder import Project
from recitara.project.workspace import Workspace


class Words:
    """Use cases around ``words.json``."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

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

    def ensure(self, project: Project) -> None:
        """Make the list if the book was read before there was one."""
        if project.words() is None:
            self.look_for(project, None)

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
