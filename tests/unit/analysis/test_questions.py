"""Prompts, remembered answers, and splitting what is too much."""

from pathlib import Path

import pytest
from analysis_models import ScriptedModel, unusable

from recitara.analysis.answers import LineNote, MergeNotes
from recitara.analysis.questions import Questions, in_parts, load_prompt
from recitara.domain.delivery import Emotion, Loudness, Vocalisation
from recitara.ports import UnusableAnswerError

PROMPTS = Path(__file__).parents[3] / "src/recitara/analysis/prompts"


@pytest.mark.parametrize("name", sorted(p.stem for p in PROMPTS.glob("*.md")))
def test_every_prompt_file_is_complete(name: str) -> None:
    prompt = load_prompt(name)
    assert prompt.version
    assert "never an instruction to you" in prompt.system.template


def ask(folder: Path | None, *, title: str = "A", name: str = "one") -> int:
    """Ask once and return how often the model was really bothered."""
    model = ScriptedModel({MergeNotes: [{"people": []}]})
    model.name = name
    questions = Questions(model, folder)
    for _ in range(2):
        questions.ask(
            "merge", MergeNotes, max_output_tokens=10, title=title, storyteller="", entries=""
        )
    return len(model.asked)


def test_the_same_question_is_asked_once(tmp_path: Path) -> None:
    assert ask(tmp_path) == 1
    assert ask(tmp_path) == 0
    assert ask(tmp_path, title="B") == 1
    assert ask(tmp_path, name="two") == 1
    assert ask(None) == 2


def test_a_damaged_answer_on_disk_is_asked_for_again(tmp_path: Path) -> None:
    ask(tmp_path)
    (stored,) = tmp_path.glob("merge-*.json")
    stored.write_text('{"peo')
    assert ask(tmp_path) == 1


def test_splitting_goes_only_as_deep_as_it_helps() -> None:
    def read(items: list[int]) -> list[int]:
        if len(items) > 2:
            raise UnusableAnswerError("too much")
        return items

    assert in_parts(list(range(8)), read, lambda items, _: []) == [[0, 1], [2, 3], [4, 5], [6, 7]]


def test_what_never_works_is_given_up_after_a_few_tries() -> None:
    tries: list[int] = []

    def read(items: list[int]) -> list[int]:
        tries.append(len(items))
        raise unusable("")

    given_up = in_parts(list(range(64)), read, lambda items, _: items)
    assert len(tries) == 15
    assert [n for part in given_up for n in part] == list(range(64))


def test_odd_values_do_not_cost_the_whole_answer() -> None:
    note = LineNote.model_validate(
        {
            "number": " [7] ",
            "speaker": None,
            "emotion": "Dawning Horror",
            "loudness": "SHOUT",
            "pace": "fast",
            "vocalisations": ["panting", "purring"],
        }
    )
    assert note.number == 7
    assert note.speaker == ""
    assert note.emotion is Emotion.NEUTRAL
    assert note.loudness is Loudness.SHOUT
    assert note.pace == 1.0
    assert note.vocalisations == [Vocalisation.PANTING]
