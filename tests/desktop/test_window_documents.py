"""Changes show at once, go out in order, and are taken back alone."""

from collections.abc import Callable

import pytest
from PySide6.QtCore import QObject

from recitara.client import Versioned
from recitara.contract.errors import ChangedMeanwhileError
from recitara.desktop.bridge.document import CHANGED_ELSEWHERE, Document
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
    def change(letter: str, *, error: RecitaraError | None = None, part: str = "") -> list:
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
            part=part,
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


def test_a_part_has_a_version_of_its_own_until_the_whole_is_read_again(wire, letters, add) -> None:
    nell, nell_again, ida = add("n", part="nell"), add("m", part="nell"), add("i", part="ida")
    wire.all()
    assert (nell, nell_again) == (["1"], ["2"])
    assert ida == [None], "we do not know the version of the others after our own change"
    letters.refresh()
    wire.all()
    after = add("o", part="ida")
    wire.all()
    assert after == ["4"]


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
