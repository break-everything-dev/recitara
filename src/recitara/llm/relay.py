"""A model without an API: requests and answers travel as files.

Every request becomes a readable ``*.prompt.md``. The user pastes it into any chat window
and saves what comes back next to it as ``*.answer.json``. Answers stay in the folder, so
an interrupted run picks up where it was.
"""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from recitara.llm.structured import ChatModel, Message
from recitara.ports import LanguageModelError

_ANSWER_SUFFIXES = (".answer.json", ".answer.md", ".answer.txt")
_POLL_S = 1.0


class RelayModel(ChatModel):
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
        super().__init__(f"relay:{label or 'manual'}", context_tokens)
        self._folder = folder
        self._timeout_s = timeout_s
        self._sleep = sleep

    def _ask(
        self,
        system: str,
        conversation: list[Message],
        shape: dict[str, Any],
        max_output_tokens: int,
    ) -> str:
        prompt = _as_page(system, conversation, shape)
        stem = self._stem_for(prompt)
        if (answer := self._read_answer(stem)) is not None:
            return answer
        page = self._folder / f"{stem}.prompt.md"
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            page.write_text(prompt, encoding="utf-8")
        except OSError as error:
            raise LanguageModelError(
                f"Cannot write to the relay folder {self._folder}: {error.strerror}."
            ) from None
        return self._wait_for_answer(stem)

    def _stem_for(self, prompt: str) -> str:
        """Same prompt, same file name; new prompts are numbered in the order they came."""
        digest = hashlib.sha256(prompt.encode()).hexdigest()[:8]
        known = sorted(self._folder.glob("*.prompt.md"))
        for page in known:
            if page.name.endswith(f"-{digest}.prompt.md"):
                return page.name.removesuffix(".prompt.md")
        return f"{len(known) + 1:04d}-{digest}"

    def _wait_for_answer(self, stem: str) -> str:
        waited = 0.0
        while waited < self._timeout_s:
            self._sleep(_POLL_S)
            waited += _POLL_S
            before = self._read_answer(stem)
            if before is None:
                continue
            self._sleep(_POLL_S)  # an editor may still be saving
            if (after := self._read_answer(stem)) == before:
                return after or ""
        raise LanguageModelError(
            f"Waiting for you: paste {self._folder / (stem + '.prompt.md')} into a chat "
            f"window, save the reply as {stem}.answer.json in the same folder, and start "
            "again. Earlier answers are kept."
        )

    def _read_answer(self, stem: str) -> str | None:
        for suffix in _ANSWER_SUFFIXES:
            path = self._folder / f"{stem}{suffix}"
            if path.is_file() and (text := path.read_text(encoding="utf-8-sig")).strip():
                return text
        return None


def _as_page(system: str, conversation: list[Message], shape: dict[str, Any]) -> str:
    parts = [system.strip()]
    for message in conversation:
        if message.role == "assistant":
            parts.append(f"## Your earlier answer\n\n{message.text.strip()}")
        else:
            parts.append(message.text.strip())
    parts.append(
        "## Form of the answer\n\nReply with one JSON object that follows this schema, and "
        f"nothing else:\n\n```json\n{json.dumps(shape, ensure_ascii=False)}\n```"
    )
    return "\n\n".join(parts) + "\n"
