"""Asks a language model and remembers the answers.

Answers are kept on disk under everything that shaped them, so an interrupted analysis
continues where it stopped and a second one costs nothing.
"""

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from pathlib import Path
from string import Template
from typing import TypeVar

from pydantic import ValidationError

from recitara.ports import LanguageModel, ModelT, UnusableAnswerError

T = TypeVar("T")
R = TypeVar("R")

_DEEPEST_SPLIT = 3


@dataclass(frozen=True, slots=True)
class Prompt:
    """A prompt file: fixed instructions and the request that changes every time."""

    name: str
    version: str
    system: Template
    request: Template


@cache
def load_prompt(name: str) -> Prompt:
    """Read ``prompts/<name>.md``. Its sections are marked by HTML comments."""
    text = (files("recitara.analysis") / "prompts" / f"{name}.md").read_text(encoding="utf-8")
    match = re.fullmatch(
        r"\s*<!-- version: (?P<version>\S+) -->\s*<!-- system -->(?P<system>.*)"
        r"<!-- request -->(?P<request>.*)",
        text,
        re.DOTALL,
    )
    if match is None:
        raise ValueError(f"prompt file {name}.md lacks its version, system or request section")
    return Prompt(
        name,
        match["version"],
        Template(match["system"].strip()),
        Template(match["request"].strip()),
    )


class Questions:
    """One model, its answers so far, and how much it can take in at once."""

    def __init__(self, model: LanguageModel, cache_dir: Path | None) -> None:
        self._model = model
        self._cache_dir = cache_dir
        self.context_tokens = model.context_tokens

    def ask(
        self, prompt_name: str, answer: type[ModelT], *, max_output_tokens: int, **values: str
    ) -> ModelT:
        """Fill in the prompt and return the model's answer, from the cache if it is there."""
        prompt = load_prompt(prompt_name)
        system = prompt.system.substitute(values)
        request = prompt.request.substitute(values)
        key = [self._model.name, prompt.name, prompt.version, system, request]
        digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()[:24]
        if (known := self._recall(prompt.name, digest, answer)) is not None:
            return known
        result = self._model.complete(
            system=system, prompt=request, schema=answer, max_output_tokens=max_output_tokens
        )
        self._remember(prompt.name, digest, result.model_dump_json())
        return result

    def _path(self, prompt_name: str, digest: str) -> Path | None:
        return self._cache_dir / f"{prompt_name}-{digest}.json" if self._cache_dir else None

    def _recall(self, prompt_name: str, digest: str, answer: type[ModelT]) -> ModelT | None:
        path = self._path(prompt_name, digest)
        if path is None or not path.exists():
            return None
        try:
            return answer.model_validate_json(path.read_text(encoding="utf-8"))
        except ValidationError:  # written by a version with another form
            return None

    def _remember(self, prompt_name: str, digest: str, text: str) -> None:
        path = self._path(prompt_name, digest)
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        Path(temporary).replace(path)


def in_parts(
    items: list[T],
    read: Callable[[list[T]], R],
    give_up: Callable[[list[T], UnusableAnswerError], R],
    *,
    _depth: int = 0,
) -> list[R]:
    """Read ``items`` in one go, or in ever smaller parts if the model cannot cope.

    Most unusable answers are too long or lose the thread, and half the text cures both.
    What still fails is handed to ``give_up``, which does without the model.
    """
    try:
        return [read(items)]
    except UnusableAnswerError as error:
        if len(items) < 2 or _depth == _DEEPEST_SPLIT:
            return [give_up(items, error)]
    half = len(items) // 2
    return [
        *in_parts(items[:half], read, give_up, _depth=_depth + 1),
        *in_parts(items[half:], read, give_up, _depth=_depth + 1),
    ]
