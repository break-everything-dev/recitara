"""Changes show at once, go out in order, and are taken back alone."""

from collections.abc import Callable

import pytest
from PySide6.QtCore import QObject
from window_builders import character

from recitara.client import Versioned
from recitara.contract.errors import ChangedMeanwhileError
from recitara.contract.versions import version_of
from recitara.desktop.bridge.document import CHANGED_ELSEWHERE, Document
from recitara.domain.cast import Cast, Character
from recitara.ports import RecitaraError


class Wire(QObject):
    """A link whose answers come when the test says so. The "client" is a plain dictionary."""

    def __init__(self) -> None:
        super().__init__()
        self.service: dict = {"value": (), "version": 1}
        self.waiting: list[Callable[[], None]] = []

    def ask(self, work, then=None, refused=None, *, lane="") -> None:
        def answer() -> None:
            try:
                result = work(self.service)
            except RecitaraError as error:
                refused(error)
            else:
                then(result)

        self.waiting.append(answer)

    def next(self) -> None:
        self.waiting.pop(0)()

    def all(self) -> None:
        while self.waiting:
            self.next()


@pytest.fixture
def wire() -> Wire:
    return Wire()


@pytest.fixture
def letters(wire: Wire) -> Document:
    """A tuple of letters that can be added to, with a version."""
    document = Document(wire, "letters", lambda s: Versioned(s["value"], str(s["version"])))
    document.want()
    wire.all()
    return document


@pytest.fixture
def refusals() -> list[str]:
    return []


@pytest.fixture
def add(letters: Document, refusals: list[str]):
    def change(letter: str, *, error: RecitaraError | None = None) -> list:
        based_on: list = []

        def send(service: dict, version: str | None):
            based_on.append(version)
            if error:
                raise error
            service["value"] += (letter.upper(),)
            service["version"] += 1
            return Versioned(letter.upper(), str(service["version"]))

        letters.change(
            send,
            expect=lambda value: (*value, letter),
            settle=lambda value, answer: (*value, answer),
            refused=refusals.append,
        )
        return based_on

    return change


def test_a_change_shows_before_the_service_has_answered(wire, letters, add) -> None:
    add("a")
    assert letters.value == ("a",)
    wire.next()
    assert letters.value == ("A",)


def test_a_refused_change_disappears_alone(wire, letters, add, refusals) -> None:
    add("a", error=RecitaraError("No."))
    add("b")
    assert letters.value == ("a", "b")
    wire.next()
    assert letters.value == ("b",)
    assert refusals == ["No."]
    wire.all()
    assert letters.value == ("B",)


def test_changes_are_based_on_the_version_the_one_before_led_to(wire, letters, add) -> None:
    first, second = add("a"), add("b")
    wire.all()
    assert (first, second) == (["1"], ["2"])


def test_if_somebody_else_was_faster_the_latest_state_shows(wire, letters, add, refusals) -> None:
    add("a", error=ChangedMeanwhileError("It was changed. Reload."))
    wire.service.update(value=("X",), version=7)
    wire.all()
    assert letters.value == ("X",)
    assert refusals == [CHANGED_ELSEWHERE]


def test_an_answer_that_crossed_our_change_is_not_believed(wire, letters, add) -> None:
    letters.refresh()
    late = wire.waiting.pop(0)
    add("a")
    wire.next()
    wire.service.update(value=("OLD",))
    late()
    assert letters.value == ("A",)
    wire.service.update(value=("NEW",))
    wire.all()
    assert letters.value == ("NEW",)


def test_a_part_goes_by_what_we_have_seen_of_it(wire) -> None:
    nell, ida = character(id="nell"), character(id="ida")
    wire.service["cast"] = Cast(characters=(nell, ida))
    cast = Document(wire, "cast", lambda service: Versioned(service["cast"], "whole"))
    cast.want()
    wire.all()
    based_on: list[str | None] = []

    def describe(who: str, words: str) -> Character:
        changed = cast.value.get(who).model_copy(update={"summary": words})

        def send(service: dict, version: str | None) -> Versioned[Character]:
            based_on.append(version)
            return Versioned(changed, version_of(changed))

        cast.change(
            send,
            expect=lambda known: known.replace(changed),
            settle=lambda known, answer: known.replace(answer),
            refused=pytest.fail,
            part=lambda known: known.get(who),
        )
        return changed

    calm, _ = describe("nell", "Calm."), describe("nell", "Not any more.")
    # Somebody else has changed Ida by now. We do not know, and must not claim to.
    wire.service["cast"] = Cast(characters=(nell, ida.model_copy(update={"summary": "Theirs"})))
    describe("ida", "Ours.")
    wire.all()
    assert based_on == [version_of(nell), version_of(calm), version_of(ida)]
    cast.change(
        lambda _, version: based_on.append(version),
        settle=lambda known, _: known,
        refused=pytest.fail,
    )
    wire.all()
    assert based_on[-1] == version_of(cast.known), "the whole is what its parts have become"


def test_what_cannot_be_read_says_why_and_what_is_there_stays(wire, letters) -> None:
    def fail(_: dict) -> None:
        raise RecitaraError("It is gone.")

    letters._read = fail
    letters.refresh()
    wire.all()
    assert str(letters.problem) == "It is gone."
    assert letters.value == ()


def test_nothing_is_said_to_change_when_nothing_did(wire, letters) -> None:
    heard: list[bool] = []
    letters.changed.connect(lambda: heard.append(True))
    letters.refresh()
    wire.all()
    assert not heard


def test_a_reading_that_failed_is_repeated_if_there_was_news_meanwhile(wire) -> None:
    answers = iter([RecitaraError("not yet"), ("a",)])

    def read(_: dict) -> tuple:
        answer = next(answers)
        if isinstance(answer, RecitaraError):
            raise answer
        return answer

    document = Document(wire, "letters", read)
    document.want()
    document.refresh()
    wire.all()
    assert document.value == ("a",)
    assert document.problem is None
