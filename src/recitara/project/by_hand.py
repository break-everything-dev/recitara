"""Questions that a person answers by carrying them to a chat window and back.

The relay model writes each question into a folder and waits for a file with the answer.
This looks into the same folder, so that the question can be shown and answered in the app.
"""

from pathlib import Path
from typing import Protocol, runtime_checkable

from recitara.contract.errors import InvalidChangeError, NotReadyError
from recitara.contract.jobs import Question
from recitara.files import write_atomically
from recitara.llm.folder import RelayFolder
from recitara.paths import home_dir

RELAY = "relay"


class Mailbox:
    """The folder in which a relay model leaves its questions, from now on."""

    def __init__(self, address: str = "") -> None:
        self._folder = RelayFolder(Path(address).expanduser() if address else home_dir() / "relay")
        # Runs that were stopped leave questions without an answer, perhaps about another book.
        # Whoever asks one of them again writes it again.
        self._from_before = self._folder.pages()

    def pending(self) -> Question | None:
        """Return the question that is being waited for, and what was wrong with its answers."""
        stem = self._latest()
        if stem is None or self._folder.answer(stem) is not None:
            return None
        remark = self._folder.remark(stem)
        if remark.is_hopeless:
            return None
        number = stem.partition("-")[0]
        return Question(
            number=int(number) if number.isdecimal() else 0,
            text=self._folder.prompt_file(stem).read_text(encoding="utf-8"),
            answer_file=str(self._folder.answer_file(stem)),
            refusals=len(remark.refused),
            refused=remark.why,
            complaint=remark.complaint,
            note=remark.note,
        )

    def answer(self, text: str) -> None:
        """Hand in the answer to the pending question."""
        if not text.strip():
            raise InvalidChangeError("The answer is empty.")
        stem, question = self._latest(), self.pending()
        if stem is None or question is None:
            raise NotReadyError("There is no question waiting for an answer right now.")
        text = text.replace("\r\n", "\n").replace("\r", "\n")  # As it will be read again.
        if text in self._folder.remark(stem).refused:
            raise InvalidChangeError(f"This is the same answer as before. {question.refused}")
        write_atomically(Path(question.answer_file), text.encode())

    def _latest(self) -> str | None:
        # A question is written the moment it is asked, so the newest one is the current one.
        asked = self._folder.pages()
        ours = [stem for stem, when in asked.items() if self._from_before.get(stem) != when]
        return max(ours, key=asked.__getitem__, default=None)


@runtime_checkable
class Asker(Protocol):
    """A ``Progress`` that can pass questions on to a person."""

    def asks_through(self, mailbox: Mailbox) -> None:
        """Watch ``mailbox`` for questions until the work is done."""
        ...
