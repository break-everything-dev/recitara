"""The folder in which a relay model and a person exchange questions and answers.

A question is a page ``0003-1f2e3d4c.prompt.md``, and its answer a file next to it. What was wrong
with an answer stands in ``0003-1f2e3d4c.remark.json``. The answer itself stays where it is, so
that it can be mended.
"""

import hashlib
from pathlib import Path

from pydantic import ValidationError

from recitara.domain.base import Model
from recitara.files import read_replaceable, write_atomically

_PROMPT = ".prompt.md"
_REMARK = ".remark.json"
_ANSWERS = (".answer.json", ".answer.md", ".answer.txt")
ANSWERS_TO_ONE = 3
"""How many answers are tried. If none is of use, the question is too much for the chat."""


class Remark(Model):
    """What there is to say about a question, besides the question."""

    refused: tuple[str, ...] = ()
    """Answers that could not be used."""
    why: str = ""
    """What is wrong with the last of them, for the person."""
    complaint: str = ""
    """The same for the chat, which may answer better then."""
    note: str = ""
    """What became of the question before this one."""

    @property
    def is_hopeless(self) -> bool:
        """Whether it was tried often enough."""
        return len(self.refused) >= ANSWERS_TO_ONE


class RelayFolder:
    """Knows which file is what. A question goes by the stem of its files."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def pages(self) -> dict[str, int]:
        """Return every question with the time when it was asked last, in nanoseconds."""
        found = sorted(self.path.glob(f"*{_PROMPT}"))
        return {page.name.removesuffix(_PROMPT): page.stat().st_mtime_ns for page in found}

    def stem_for(self, text: str) -> str:
        """Same question, same name; new ones are numbered in the order they came."""
        digest = hashlib.sha256(text.encode()).hexdigest()[:8]
        known = list(self.pages())
        found = next((stem for stem in known if stem.endswith(f"-{digest}")), None)
        return found or f"{len(known) + 1:04d}-{digest}"

    def ask(self, stem: str, text: str) -> None:
        """Put a question into the folder. The newest one is the one that is waited for."""
        self.path.mkdir(parents=True, exist_ok=True)
        page = self.prompt_file(stem)
        if page.exists():
            page.touch()
        else:
            # In one step: somebody may be looking for it, and would find it empty.
            write_atomically(page, text.encode())

    def prompt_file(self, stem: str) -> Path:
        """Return where the question is."""
        return self.path / f"{stem}{_PROMPT}"

    def answer_file(self, stem: str) -> Path:
        """Return where its answer should go."""
        return self.path / f"{stem}{_ANSWERS[0]}"

    def answer(self, stem: str) -> str | None:
        """Return an answer that has not been refused yet."""
        refused = self.remark(stem).refused
        files = [self.path / f"{stem}{suffix}" for suffix in _ANSWERS]
        texts = [_read(file) for file in files if file.is_file()]
        return next((text for text in texts if text.strip() and text not in refused), None)

    def remark(self, stem: str) -> Remark:
        """Return what there is to say about a question."""
        try:
            return Remark.model_validate_json(read_replaceable(self.path / f"{stem}{_REMARK}"))
        except (FileNotFoundError, ValidationError):
            return Remark()

    def say(self, stem: str, remark: Remark) -> None:
        """Write down what there is to say about a question."""
        write_atomically(self.path / f"{stem}{_REMARK}", remark.model_dump_json(indent=2).encode())


def _read(file: Path) -> str:
    """Read an answer that somebody may be saving at this very moment, with any editor."""
    text = read_replaceable(file).decode("utf-8-sig")
    return text.replace("\r\n", "\n")
