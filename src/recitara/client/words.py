"""Calls about names and unusual words."""

from urllib.parse import unquote

from recitara.client.calls import Calls, at
from recitara.client.cast import Audition
from recitara.contract.words import HearWordRequest, WordChange, WordInfo


class WordCalls(Calls):
    """How the names and unusual words of a book are said."""

    def words(self, project: str) -> list[WordInfo]:
        """List them, doubtful and frequent ones first."""
        return self._get(list[WordInfo], at("projects", project, "words"))

    def change_word(self, project: str, word: str, said: str) -> list[WordInfo]:
        """Have a word said as ``said``, or forget that if it is empty. Returns the list."""
        change = WordChange(word=word, said=said)
        return self._send("PATCH", list[WordInfo], at("projects", project, "words"), change)

    def hear_word(
        self, project: str, word: str, *, said: str = "", in_sentence: bool = True
    ) -> Audition:
        """Hear a word from the narrator, alone or in its sentence, perhaps said another way."""
        request = HearWordRequest(word=word, said=said, in_sentence=in_sentence)
        answer = self._ask("POST", at("projects", project, "words", "hear"), body=request)
        return Audition(unquote(answer.headers["X-Recitara-Text"]), answer.content)
