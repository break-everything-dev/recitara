"""Finding and checking answers in whatever a model sends back."""

from enum import StrEnum
from typing import Any

import pytest
from pydantic import BaseModel, Field

from recitara.llm.structured import ChatModel, Message, find_json, plain_schema
from recitara.ports import UnusableAnswerError


class Colour(StrEnum):
    RED = "red"
    BLUE = "blue"


class Item(BaseModel):
    """Our own remark, which the model does not need."""

    colour: Colour = Colour.RED
    weight: float = Field(default=0.5, ge=0, le=1, description="0 to 1")


class Answer(BaseModel):
    items: list[Item]
    note: str = ""


class ScriptedModel(ChatModel):
    """Says what it is told to say, and remembers what it was asked."""

    def __init__(self, *answers: str) -> None:
        super().__init__("scripted:test", 1000)
        self.answers = list(answers)
        self.asked: list[list[Message]] = []

    def _ask(
        self,
        system: str,
        conversation: list[Message],
        shape: dict[str, Any],
        max_output_tokens: int,
    ) -> str:
        self.asked.append(list(conversation))
        return self.answers.pop(0)


GOOD = '{"items": [{"colour": "blue", "weight": 0.1}], "note": "ok"}'


@pytest.mark.parametrize(
    "text",
    [
        GOOD,
        f"Here you are:\n```json\n{GOOD}\n```\nAnything else?",
        f'<think>Maybe {{"items": []}}? No.</think>{GOOD}',
        f'The set {{a, b}} aside, and {{"unrelated": 1}}, I say {GOOD}',
    ],
)
def test_finds_the_answer_among_chatter(text: str) -> None:
    model = ScriptedModel(text)
    answer = model.complete(system="", prompt="?", schema=Answer)
    assert answer.items[0].colour is Colour.BLUE
    assert len(model.asked) == 1


def test_a_line_break_inside_a_string_is_forgiven() -> None:
    assert find_json('{"note": "two\nlines"}', expected={"note"}) == {"note": "two\nlines"}


def test_a_malformed_answer_is_sent_back_once_with_the_reason() -> None:
    model = ScriptedModel('{"items": [{"colour": "green", "weight": 3}]}', GOOD)
    assert model.complete(system="", prompt="?", schema=Answer).note == "ok"
    question, first_try, complaint = model.asked[1]
    assert question.text == "?"
    assert "green" in first_try.text
    assert "items.0.colour" in complaint.text
    assert "items.0.weight" in complaint.text


def test_gives_up_after_the_second_malformed_answer() -> None:
    model = ScriptedModel("I would rather not.", '{"items": [')
    with pytest.raises(UnusableAnswerError, match="no complete JSON object"):
        model.complete(system="", prompt="?", schema=Answer)


def test_schema_keeps_to_what_every_service_accepts() -> None:
    assert plain_schema(Answer) == {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "colour": {"type": "string", "enum": ["red", "blue"]},
                        "weight": {"type": "number", "description": "0 to 1"},
                    },
                    "required": ["colour", "weight"],
                    "additionalProperties": False,
                },
            },
            "note": {"type": "string"},
        },
        "required": ["items", "note"],
        "additionalProperties": False,
    }
