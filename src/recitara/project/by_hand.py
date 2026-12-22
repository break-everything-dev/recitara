"""Questions that a person answers by carrying them to a chat window and back.

The relay model writes each question into a folder and waits for a file with the answer.
This looks into the same folder, so that the question can be shown and answered in the app.
"""

import re
from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import Field

from recitara.domain.base import Model
from recitara.paths import home_dir
from recitara.project.errors import InvalidChangeError, NotReadyError
from recitara.project.files import write_atomically

RELAY = "relay"
_PROMPT = ".prompt.md"
_ANSWERS = (".answer.json", ".answer.md", ".answer.txt")


class Question(Model):
    """One question that waits for an answer."""

    number: int = Field(description="Counts the questions, so that a new one is noticed")
    text: str = Field(description="To be pasted into a chat as it is")
    answer_file: str = Field(description="Where the answer may also be saved by hand")


class Mailbox:
    """The folder in which a relay model leaves its questions."""

    def __init__(self, address: str = "") -> None:
        self.folder = Path(address).expanduser() if address else home_dir() / "relay"

    def pending(self) -> Question | None:
        """Return the question that is being waited for."""
        page = self._latest()
        if page is None:
            return None
        stem = page.name.removesuffix(_PROMPT)
        if any((self.folder / f"{stem}{suffix}").exists() for suffix in _ANSWERS):
            return None
        number = re.match(r"\d+", stem)
        return Question(
            number=int(number[0]) if number else 0,
            text=page.read_text(encoding="utf-8"),
            answer_file=str(self.folder / f"{stem}{_ANSWERS[0]}"),
        )

    def answer(self, text: str) -> None:
        """Hand in the answer to the pending question."""
        if not text.strip():
            raise InvalidChangeError("The answer is empty.")
        question = self.pending()
        if question is None:
            raise NotReadyError("There is no question waiting for an answer right now.")
        write_atomically(Path(question.answer_file), text.encode())

    def _latest(self) -> Path | None:
        # A question is written the moment it is asked, so the newest one is the current one.
        # Older ones without an answer were left behind by runs that were stopped.
        pages = list(self.folder.glob(f"*{_PROMPT}"))
        return max(pages, key=lambda page: page.stat().st_mtime_ns, default=None)


@runtime_checkable
class Asker(Protocol):
    """A ``Progress`` that can pass questions on to a person."""

    def asks_through(self, mailbox: Mailbox) -> None:
        """Watch ``mailbox`` for questions until the work is done."""
        ...
