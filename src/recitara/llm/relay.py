"""A model without an API: requests and answers travel as files.

Every request becomes a readable ``*.prompt.md``. The user pastes it into any chat window
and saves what comes back next to it as ``*.answer.json``. Answers stay in the folder, so
an interrupted run picks up where it was.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from recitara.llm.folder import ANSWERS_TO_ONE, RelayFolder, Remark
from recitara.llm.structured import (
    IncompleteAnswerError,
    parse_answer,
    plain_schema,
    repair_request,
)
from recitara.ports import HandQuestion, LanguageModelError, ModelT, UnusableAnswerError

_POLL_S = 1.0
_LONGEST_REASON = 200


class RelayModel:
    """Writes prompts into a folder and reads answers from it."""

    def __init__(
        self,
        folder: Path,
        label: str,
        context_tokens: int,
        *,
        timeout_s: float,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._name = f"relay:{label or 'manual'}"
        self._context_tokens = context_tokens
        self._folder = RelayFolder(folder)
        self._timeout_s = timeout_s
        self._sleep = sleep
        self._note = ""
        self.while_waiting: Callable[[HandQuestion], None] = lambda question: None

    @property
    def name(self) -> str:
        """Provider and model, e.g. ``relay:manual``."""
        return self._name

    @property
    def context_tokens(self) -> int:
        """How much a chat window takes."""
        return self._context_tokens

    def complete(
        self, *, system: str, prompt: str, schema: type[ModelT], max_output_tokens: int = 4096
    ) -> ModelT:
        """Ask, and ask the same again if the answer cannot be used, saying why.

        A person is told instead of being sent a new question: they have the chat before them, and
        may only have missed the end of the answer. If nothing helps, it raises
        ``UnusableAnswerError`` like any model, so that less is asked at a time.
        """
        page = _as_page(system, prompt, plain_schema(schema))
        stem = self._folder.stem_for(page)
        while True:
            answer = self._read_answer(stem)
            if answer is None:
                if self._folder.remark(stem).is_hopeless:
                    self._note = _GAVE_UP
                    raise UnusableAnswerError(f"{ANSWERS_TO_ONE} answers could not be used")
                answer = self._wait_for_answer(stem, page)
            try:
                return parse_answer(answer, schema)
            except ValueError as problem:
                self._refuse(stem, answer, problem)

    def _refuse(self, stem: str, answer: str, problem: ValueError) -> None:
        before = self._folder.remark(stem)
        remark = Remark(
            refused=(*before.refused, answer),
            why=_for_people(problem),
            complaint=repair_request(problem),
        )
        self._folder.say(stem, remark)

    def _wait_for_answer(self, stem: str, page: str) -> str:
        try:
            if self._note:
                self._folder.path.mkdir(parents=True, exist_ok=True)
                known = self._folder.remark(stem)
                self._folder.say(stem, known.model_copy(update={"note": self._note}))
                self._note = ""
            self._folder.ask(stem, page)
        except OSError as error:
            raise LanguageModelError(
                f"Cannot write to the relay folder {self._folder.path}: {error.strerror}."
            ) from None
        remark = self._folder.remark(stem)
        question = HandQuestion(
            number=int(stem.partition("-")[0]),
            text=page,
            prompt_file=self._folder.prompt_file(stem),
            answer_file=self._folder.answer_file(stem),
            refused=remark.why,
            note=remark.note,
        )
        waited = 0.0
        seen: str | None = None
        while True:
            self.while_waiting(question)
            answer = self._read_answer(stem)
            if answer is not None and answer == seen:
                return answer  # unchanged for a second, so no editor is still saving it
            seen = answer
            if waited >= self._timeout_s:
                break
            self._sleep(_POLL_S)
            waited += _POLL_S
        raise LanguageModelError(
            f"Nobody has answered yet. Paste {question.prompt_file} into a chat window, save "
            f"the reply as {question.answer_file.name} in the same folder, and start again. "
            "Earlier answers are kept."
        )

    def _read_answer(self, stem: str) -> str | None:
        return self._folder.answer(stem)


_GAVE_UP = (
    f"None of {ANSWERS_TO_ONE} answers to the question before could be used, so Recitara goes on "
    "without them. Where it can, it asks about less text at a time."
)


def _for_people(problem: ValueError) -> str:
    if isinstance(problem, IncompleteAnswerError):
        return (
            "It is not complete. Copy the whole answer, from the first { to the last }. If the "
            "chat stopped in the middle, let it answer again."
        )
    reason = str(problem)
    if len(reason) > _LONGEST_REASON:
        reason = f"{reason[:_LONGEST_REASON].rstrip()} …"
    return (
        f"It is not in the form that the question asks for ({reason}). Let the chat answer again."
    )


def _as_page(system: str, prompt: str, shape: dict[str, Any]) -> str:
    form = (
        "## Form of the answer\n\nReply with one JSON object that follows this schema, and "
        f"nothing else:\n\n```json\n{json.dumps(shape, ensure_ascii=False)}\n```"
    )
    return "\n\n".join((system.strip(), prompt.strip(), form)) + "\n"
