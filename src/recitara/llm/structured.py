"""Getting a typed answer out of a chat model, whichever way it prefers to give one."""

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from recitara.ports import ModelT, UnusableAnswerError

_THINKING = re.compile(r"<think(?:ing)?>.*?</think(?:ing)?>", re.DOTALL)
_KEPT_KEYWORDS = {"type", "enum", "const", "anyOf", "description", "items"}


class IncompleteAnswerError(ValueError):
    """There is no whole JSON object in an answer. Often the end was cut off."""


@dataclass(frozen=True, slots=True)
class Message:
    """One turn of the conversation."""

    role: Literal["user", "assistant"]
    text: str


class ChatModel(ABC):
    """A chat service made to answer in a structure.

    Subclasses only know how to send messages. Checking the answer, and asking once more
    when it is malformed, is the same everywhere.
    """

    def __init__(self, name: str, context_tokens: int) -> None:
        self._name = name
        self._context_tokens = context_tokens

    @property
    def name(self) -> str:
        """Provider and model, e.g. ``ollama:qwen3.5:9b``."""
        return self._name

    @property
    def context_tokens(self) -> int:
        """Usable context window."""
        return self._context_tokens

    def complete(
        self, *, system: str, prompt: str, schema: type[ModelT], max_output_tokens: int = 4096
    ) -> ModelT:
        """Ask, validate, and if needed ask once more with the reason it was not accepted."""
        shape = plain_schema(schema)
        conversation = [Message("user", prompt)]
        answer = self._ask(system, conversation, shape, max_output_tokens)
        try:
            return parse_answer(answer, schema)
        except ValueError as problem:
            conversation += [
                Message("assistant", answer or "(no answer)"),
                Message("user", repair_request(problem)),
            ]
        answer = self._ask(system, conversation, shape, max_output_tokens)
        try:
            return parse_answer(answer, schema)
        except ValueError as problem:
            raise UnusableAnswerError(
                f"{self.name} answered twice, but not in the form we need: {problem}"
            ) from None

    @abstractmethod
    def _ask(
        self,
        system: str,
        conversation: list[Message],
        shape: dict[str, Any],
        max_output_tokens: int,
    ) -> str:
        """Send the conversation and return the text of the answer, which may be malformed.

        Raises ``UnusableAnswerError`` when asking again cannot help, for example because
        the answer was cut off at the length limit.
        """


def parse_answer(text: str, schema: type[ModelT]) -> ModelT:
    """Find the JSON object in ``text`` and validate it. Raises ``ValueError`` with a reason."""
    value = find_json(text, expected=set(schema.model_fields))
    try:
        return schema.model_validate(value)
    except ValidationError as error:
        # Written for the model: where, and what is wrong, without pydantic's web links.
        lines = [
            f"{'.'.join(str(part) for part in issue['loc']) or 'top level'}: {issue['msg']}"
            for issue in error.errors(include_url=False)[:8]
        ]
        raise ValueError("; ".join(lines)) from None


def find_json(text: str, *, expected: set[str]) -> dict[str, Any]:
    """Return the first JSON object in ``text`` that has one of the ``expected`` keys.

    Models without structured output wrap their answer in prose, code fences or an account
    of their thoughts, and the thoughts may contain draft JSON.
    """
    text = _THINKING.sub("", text)
    decoder = json.JSONDecoder(strict=False)
    fallback: dict[str, Any] | None = None
    position = text.find("{")
    while position != -1:
        try:
            value, end = decoder.raw_decode(text, position)
        except ValueError:
            position = text.find("{", position + 1)
            continue
        if isinstance(value, dict):
            if expected & value.keys():
                return value
            fallback = value if fallback is None else fallback
        position = text.find("{", end)
    if fallback is not None:
        return fallback
    raise IncompleteAnswerError("the answer contains no complete JSON object")


def plain_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """Return a JSON schema every service accepts.

    The services support different subsets, so this keeps to what they have in common:
    references are written out, every property is required, nothing extra is allowed, and
    limits are left to our own validation.
    """
    full = schema.model_json_schema()
    definitions = full.get("$defs", {})

    def simplify(node: dict[str, Any]) -> dict[str, Any]:
        if "$ref" in node:
            # What describes a definition is its docstring, written for us, not the model.
            target = {**definitions[node["$ref"].rsplit("/", 1)[-1]], "description": None}
            node = {**target, **{k: v for k, v in node.items() if k != "$ref"}}
        result = {k: v for k, v in node.items() if k in _KEPT_KEYWORDS and v is not None}
        if "items" in result:
            result["items"] = simplify(result["items"])
        if "anyOf" in result:
            result["anyOf"] = [simplify(option) for option in result["anyOf"]]
        if node.get("type") == "object":
            properties = node.get("properties", {})
            result["properties"] = {name: simplify(p) for name, p in properties.items()}
            result["required"] = list(properties)
            result["additionalProperties"] = False
        return result

    return simplify({**full, "description": None})


def repair_request(problem: ValueError) -> str:
    """Tell a model what was wrong with its answer."""
    return (
        f"That answer could not be used: {problem}\n\n"
        "Please answer the original request again, completely, as one JSON object in the "
        "structure that was asked for. No other text."
    )
