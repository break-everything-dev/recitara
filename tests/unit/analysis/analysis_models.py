"""Language models that say what a test wants them to say."""

from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BaseModel

from recitara.analysis.answers import (
    LineNotes,
    MergeNotes,
    PeopleNotes,
    SceneNotes,
    VoiceNotes,
)
from recitara.analysis.words.answers import PlaceNotes, WordNotes
from recitara.ports import ModelT, UnusableAnswerError

Answer = dict[str, Any] | BaseModel | Exception | Callable[[str], Any]
NOTHING: dict[type[BaseModel], dict[str, Any]] = {
    PeopleNotes: {"people": []},
    MergeNotes: {"people": []},
    VoiceNotes: {"voices": []},
    LineNotes: {"lines": []},
    SceneNotes: {"scenes": []},
    WordNotes: {"words": []},
    PlaceNotes: {"places": []},
}


class ScriptedModel:
    """Answers each kind of question from its own list; the last answer repeats."""

    name = "scripted:test"

    def __init__(
        self, answers: dict[type[BaseModel], Sequence[Answer]], *, context_tokens: int = 100_000
    ) -> None:
        self._answers = {kind: list(given) for kind, given in answers.items()}
        self.context_tokens = context_tokens
        self.asked: list[tuple[type[BaseModel], str, str]] = []

    def complete(
        self, *, system: str, prompt: str, schema: type[ModelT], max_output_tokens: int = 4096
    ) -> ModelT:
        self.asked.append((schema, system, prompt))
        given = self._answers.get(schema) or [NOTHING[schema]]
        answer = given.pop(0) if len(given) > 1 else given[0]
        if callable(answer) and not isinstance(answer, BaseModel):
            answer = answer(prompt)
        if isinstance(answer, Exception):
            raise answer
        return schema.model_validate(answer)

    def prompts(self, kind: type[BaseModel]) -> list[str]:
        """Every request of one kind, in order."""
        return [prompt for schema, _, prompt in self.asked if schema is kind]


class SilentModel:
    """Fails the test if anybody asks it anything."""

    name = "scripted:test"
    context_tokens = 100_000

    def complete(self, **_: Any) -> Any:
        raise AssertionError("this should have come from the cache")


def unusable(_: str) -> Exception:
    """What a provider raises when the model talks nonsense."""
    return UnusableAnswerError("nonsense")
