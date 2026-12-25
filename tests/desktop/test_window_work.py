"""What goes on in the background, what is over, and the service that does it."""

from datetime import timedelta

from sampled import SampledWindow, wait_until
from window_builders import START, job

from recitara.contract.jobs import JobKind, JobState
from recitara.contract.outcomes import RenderOutcome
from recitara.contract.projects import CheckCounts
from recitara.contract.services import Health
from recitara.desktop.bridge.link import LinkState
from recitara.desktop.model import work as says

GHOST = "the-canterville-ghost"


def headings(sample: SampledWindow) -> list[str]:
    return [row["heading"] for row in sample.recitara.bridge.settings.work.past.rows]


def test_what_is_over_says_what_came_of_it_or_why_it_stopped() -> None:
    done = RenderOutcome(
        summary="Recorded 3 chapters; 20 min in all.",
        recorded=(0, 1, 2),
        remixed=(),
        unchanged=(),
        duration_s=1200,
        checks=CheckCounts(),
    )
    well = job(state=JobState.SUCCEEDED, result=done, finished_at=START)
    said = says.describe_past(well, "Emma")
    assert (said["heading"], said["text"]) == ("Recorded “Emma”", done.summary)
    assert not said["failed"]
    ill = job(id="2", state=JobState.FAILED, error="The disk is full.", finished_at=START)
    said = says.describe_past(ill, "Emma")
    assert (said["heading"], said["text"], said["failed"]) == (
        "Recording “Emma”",
        "The disk is full.",
        True,
    )
    later = ill.model_copy(update={"id": "3", "finished_at": START + timedelta(hours=1)})
    assert [j.id for j in says.past([well, job(id="4"), later])] == ["3", "job-1"]


def test_the_service_says_how_it_is() -> None:
    health = Health(version="1.0", pid=42, ffmpeg=True)
    assert says.describe_service(health, 0) == (
        "It is running, version 1.0, process 42, with nothing to do at the moment."
    )
    assert "with 1 thing to do" in says.describe_service(health, 1)
    assert says.describe_service(None, 0).startswith("It is not running.")


def test_work_for_any_book_is_seen_and_stopped_in_one_place(open_window) -> None:
    sample = open_window("recording")
    sample.show("make", GHOST)
    sample.served.client.make("middlemarch")
    sample.hub.navigation.openSettings("work")
    wait_until(lambda: "Making “Middlemarch”: waiting for its turn" in sample.words(), "both")
    assert "Recording “The Canterville Ghost”" in sample.words()
    assert GHOST not in "".join(
        row["detail"] for row in sample.recitara.bridge.settings.work.active.rows
    )
    for left in (1, 0):
        sample.click(sample.items("Button", text="Stop")[-1])
        wait_until(lambda n=left: len(sample.hub.jobs.active) == n, "one less")
        sample.settle()
    assert "Nothing is being worked on." in sample.words()
    assert set(headings(sample)) == {"Making “Middlemarch”", "Recording “The Canterville Ghost”"}
    assert "Stopped. What was finished is kept." in sample.words()


def test_the_reason_why_something_failed_can_still_be_read_later(window) -> None:
    window.served.client.install_engine("qwen3")
    wait_until(lambda: window.hub.jobs.latest("qwen3"), "the installation")
    wait_until(lambda: window.hub.jobs.latest("qwen3").finished, "its end")
    window.show("make", GHOST)
    window.click(window.item("Words", text="One step at a time"))
    window.click(window.item("Link", text="What was done before"))
    window.settle()
    assert "Installing Qwen3-TTS" in window.words()
    assert "The disk is full." in window.words()


def test_a_long_past_is_shown_in_parts(window) -> None:
    window.show("settings", part="work")
    assert "Nothing has been done yet." in window.words()
    for number in range(25):
        when = START + timedelta(minutes=number)
        window.hub.jobs.remember(
            job(id=f"j{number}", kind=JobKind.EXPORT, state=JobState.CANCELLED, finished_at=when)
        )
    window.settle()
    assert len(headings(window)) == 20
    window.click(window.item("Button", text="Show 5 more"))
    assert len(headings(window)) == 25


def test_the_service_can_be_ended_while_the_window_stays(open_window) -> None:
    sample = open_window("recording")
    sample.show("make", GHOST)
    sample.hub.navigation.openSettings("work")
    sample.settle()
    sample.click(sample.item("Button", text="End it…"))
    assert "This stops: Recording “The Canterville Ghost”." in sample.words()
    sample.click(sample.item("Button", text="Let it go on"))
    assert sample.hub.jobs.active
    sample.click(sample.item("Button", text="End it…"))
    sample.click(sample.item("Button", text="Stop the work and end it"))
    wait_until(lambda: sample.hub.link.state is LinkState.ENDED, "the end")
    sample.settle()
    assert "It is not running." in sample.words()
    assert sample.items("Button", text="Start it")
