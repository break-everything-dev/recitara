"""What crosses the wire arrives as it was sent."""

from datetime import UTC, datetime, timedelta

import pytest

from recitara.client.streams import events_in
from recitara.contract.errors import BusyError, ErrorMessage, NotReadyError
from recitara.contract.jobs import Job, JobKind, JobState, Question, Step
from recitara.contract.keys import KEY_VARIABLES, from_header, keys_in, to_header
from recitara.contract.outcomes import (
    AnalyseOutcome,
    ExportOutcome,
    MakeOutcome,
    Outcome,
    RenderOutcome,
)
from recitara.llm import list_providers
from recitara.ports import EngineUnavailableError, RecitaraError
from recitara.tts.registry import list_engines

NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
RENDERED = RenderOutcome(summary="Recorded.", recorded=(1,))
EXPORTED = ExportOutcome(summary="Wrote.", files=("/a/b.mp3",))


@pytest.mark.parametrize(
    "result",
    [
        None,
        Outcome(summary="Done.", warnings=("But.",)),
        AnalyseOutcome(summary="Found."),
        RENDERED,
        EXPORTED,
        MakeOutcome(summary="Made.", rendered=RENDERED, exported=EXPORTED),
    ],
)
def test_every_kind_of_result_keeps_its_type(result: Outcome | None) -> None:
    job = Job(id="1", kind=JobKind.MAKE, subject="emma", created_at=NOW, result=result)
    assert Job.model_validate_json(job.model_dump_json()) == job


@pytest.mark.parametrize("kind", [BusyError, NotReadyError, EngineUnavailableError, RecitaraError])
def test_errors_stay_what_they_are(kind: type[RecitaraError]) -> None:
    sent = ErrorMessage.of(kind("Not now.")).model_dump_json()
    error = ErrorMessage.model_validate_json(sent).error()
    assert (type(error), str(error)) == (kind, "Not now.")


def test_an_error_of_an_unknown_kind_is_a_plain_one() -> None:
    assert type(ErrorMessage(detail="x", kind="from the future").error()) is RecitaraError


def running(done: int, seconds: float, **values: object) -> float | None:
    job = Job(
        id="1",
        kind=JobKind.RENDER,
        subject="emma",
        state=JobState.RUNNING,
        done=done,
        total=100,
        created_at=NOW,
        started_at=NOW - timedelta(seconds=seconds),
        **values,
    )
    return job.seconds_left(NOW)


def test_the_time_left_is_told_once_it_can_be_known() -> None:
    assert running(25, 60) == pytest.approx(180)
    assert running(1, 60) is None
    assert running(25, 5) is None
    question = Question(number=1, text="Who?", answer_file="x")
    assert running(25, 60, question=question) is None


def test_the_time_left_counts_within_the_current_step() -> None:
    step = Step(kind=JobKind.RENDER, number=2, of=3, started_at=NOW - timedelta(seconds=30))
    assert running(50, 3000, step=step) == pytest.approx(30)


def test_events_survive_being_cut_anywhere_and_odd_characters() -> None:
    text = 'event: news\ndata: {"line": "a\u2028b\x85c"}\n\n: still here\n\nevent: x\ndata: 2\n\n'
    data = text.encode()
    whole = [("news", b'{"line": "a\xe2\x80\xa8b\xc2\x85c"}'), ("x", b"2")]
    for size in (1, 7, len(data)):
        chunks = [data[i : i + size] for i in range(0, len(data), size)]
        assert list(events_in(chunks)) == whole


def test_only_keys_travel() -> None:
    around = {"OPENAI_API_KEY": "sk-1", "RECITARA_GEMINI_API_KEY": "g", "GITHUB_TOKEN": "no"}
    sent = to_header(keys_in(around))
    assert "sk-1" not in sent
    assert from_header(sent) == {"OPENAI_API_KEY": "sk-1", "RECITARA_GEMINI_API_KEY": "g"}
    assert from_header(to_header({"PATH": "/evil", "OPENAI_API_KEY": "x"})) == {
        "OPENAI_API_KEY": "x"
    }
    for damaged in ("", "%%%", "bm90IGpzb24=", "WzFd"):
        assert from_header(damaged) == {}


def test_the_keys_of_every_service_can_travel() -> None:
    needing = [p.id for p in list_providers() if p.needs_key]
    needing += [e.id for e in list_engines() if e.tier.value == "remote"]
    for service in needing:
        assert f"RECITARA_{service.upper().replace('-', '_')}_API_KEY" in KEY_VARIABLES
