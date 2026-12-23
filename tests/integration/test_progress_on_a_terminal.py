"""What the command line shows of a job, for people and for log files."""

import io

import pytest
from rich.console import Console

from recitara.cli.display import showing
from recitara.contract.jobs import Job, JobKind, JobState, Question
from recitara.project.manifest import now


def asks(message: str, **question: object) -> Job:
    known = {"number": 3, "text": "Who?", "answer_file": "/relay/0003-ab.answer.json", **question}
    return Job(
        id="1",
        kind=JobKind.ANALYSE,
        subject="emma",
        state=JobState.RUNNING,
        stage="characters",
        message=message,
        question=Question.model_validate(known),
        created_at=now(),
    )


@pytest.mark.parametrize("terminal", [True, False])
def test_a_refused_answer_is_told_at_once_and_only_once(terminal: bool) -> None:
    paper = io.StringIO()
    plain = {"markup": False, "highlight": False}  # As the command line has it.
    console = Console(file=paper, force_terminal=terminal, width=200, **plain)
    refused = asks("The answer to question 3 cannot be used.", refusals=1, refused="Too short.")
    with showing(console) as show:
        for job in (asks("Question 3 waits for you."), refused, refused, refused):
            show(job)
    # On a terminal the message also stands behind the bar, which is drawn again and again.
    lines = [
        line for line in paper.getvalue().splitlines() if not terminal or "Meeting" not in line
    ]
    assert sum("Question 3 waits for you." in line for line in lines) == 1
    assert sum("cannot be used" in line for line in lines) == 1
