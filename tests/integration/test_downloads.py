"""What comes from the internet is said beforehand, fetched first, and done without if need be."""

from collections.abc import Callable
from pathlib import Path

import pytest
from studio_fakes import PerfectEars, ToneEngine, render_chapter
from terminal import Run, ok

from recitara.cli import downloads as command
from recitara.contract.downloads import Download
from recitara.contract.errors import NotFoundError
from recitara.contract.jobs import JobKind
from recitara.fetch import DownloadError
from recitara.internet import OfflineError
from recitara.ports import EngineUnavailableError
from recitara.project.studio import Studio


class Internet:
    """Stands in for the listening model, the sounds and the voices, none of which is here yet."""

    def __init__(self) -> None:
        self.fetched: list[str] = []
        self.problem: Exception | None = None
        self.refuses: set[str] = set()
        self.heard = 0
        self.engine = ToneEngine()
        self.engine.available, self.engine.is_only_a_download_away = False, True
        self.engine._info = self.engine.info.model_copy(
            update={"download_mb": 354, "hosts": ("huggingface.co", "github.com")}
        )

    def tools(self) -> dict[str, object]:
        return {
            "listening_model": self._listening,
            "fetch_listening_model": lambda name="auto", language="en", progress=None: self._get(
                "listening"
            ),
            "sounds_to_fetch": self._sounds,
            "fetch_all_sounds": lambda progress: self._get("sounds"),
            "install_engine": self._install,
            "render_chapter": self._render,
        }

    def _get(self, what: str) -> None:
        if self.problem:
            raise self.problem
        if what in self.refuses:
            raise DownloadError(f"Could not download {what}: the server asks for a pause.")
        self.fetched.append(what)

    def _install(self, engine: str, progress: object = None) -> None:
        self._get(engine)
        self.engine.available = True

    def _listening(self, name: str = "auto", language: str = "en") -> Download:
        here = "listening" in self.fetched
        host = ("huggingface.co",)
        return Download(
            id="listening", name="the listening model", size_mb=148, hosts=host, here=here
        )

    def _sounds(self, library: object, wishes: object) -> Download:
        hosts = ("huggingface.co", "upload.wikimedia.org")
        size = 190 if wishes is None else 12
        here = "sounds" in self.fetched
        return Download(id="sounds", name="sounds", size_mb=size, hosts=hosts, here=here)

    def _render(self, *args: object, **options: object) -> object:
        self.heard += isinstance(options["recogniser"], PerfectEars)
        return render_chapter(*args, **options)  # type: ignore[arg-type]


@pytest.fixture(autouse=True)
def _online(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("RECITARA_OFFLINE", raising=False)


@pytest.fixture
def internet() -> Internet:
    return Internet()


@pytest.fixture
def studio(make_studio: Callable[..., Studio], internet: Internet) -> Studio:
    return make_studio(internet.engine, **internet.tools())


@pytest.fixture
def house(studio: Studio, book_file: Path) -> str:
    return studio.intake.from_paths([book_file]).id


def lines(studio: Studio, project: str, work: JobKind = JobKind.MAKE) -> list[str]:
    return [item.line for item in studio.making.will_fetch(project, work).downloads]


def test_before_a_book_is_made_everything_it_will_fetch_is_said(studio: Studio, house: str) -> None:
    assert lines(studio, house) == [
        "The voices of Tones, 354 MB from huggingface.co and github.com",
        "The listening model, 148 MB from huggingface.co",
        "The background sounds that the book turns out to need, up to 190 MB from huggingface.co "
        "and upload.wikimedia.org",
    ]
    assert lines(studio, house, JobKind.ANALYSE) == [], "reading needs none of this"
    studio.reading.analyse(house, provider="none")
    assert lines(studio, house, JobKind.RENDER)[2].startswith("Sounds, 12 MB from")
    settings = {"soundscape": {"enabled": False}, "validation": {"enabled": False}}
    studio.details.update(house, settings=settings)
    assert len(lines(studio, house)) == 1


def test_nothing_is_announced_once_everything_is_here_or_done(studio: Studio, house: str) -> None:
    studio.making.make(house)
    studio.downloads.fetch("sounds")
    announced = studio.making.will_fetch(house, JobKind.RENDER, force=True)
    assert (announced.downloads, announced.notes) == ((), ())
    assert lines(studio, house) == []


def test_downloads_come_before_the_reading(
    make_studio: Callable[..., Studio], internet: Internet, book_file: Path
) -> None:
    from studio_fakes import analyse_book

    def analyse(*args: object, **options: object) -> object:
        assert internet.fetched == ["tones", "listening"]
        return analyse_book(*args, **options)  # type: ignore[arg-type]

    studio = make_studio(internet.engine, **{**internet.tools(), "analyse_book": analyse})
    studio.making.make(studio.intake.from_paths([book_file]).id)


def test_without_voices_nothing_is_begun_and_the_advice_can_be_followed(
    make_studio: Callable[..., Studio], internet: Internet, book_file: Path
) -> None:
    def analyse(*_: object, **__: object) -> None:
        raise AssertionError("the book was read for nothing")

    studio = make_studio(
        internet.engine, ToneEngine("beeps"), **{**internet.tools(), "analyse_book": analyse}
    )
    book = studio.intake.from_paths([book_file]).id
    studio.details.update(book, settings={"engine": "tones"})
    internet.problem = DownloadError("Could not download the voices of Tones from huggingface.co")
    with pytest.raises(EngineUnavailableError) as stopped:
        studio.making.make(book)
    told = str(stopped.value)
    assert "from huggingface.co. Check your connection and start again" in told
    assert told.endswith("These voices are on this computer: Beeps (beeps).")


@pytest.mark.parametrize(
    "problem", [DownloadError("no route"), OfflineError("Recitara is set to stay offline")]
)
def test_without_the_listening_model_a_book_is_recorded_now_and_checked_later(
    studio: Studio, internet: Internet, house: str, problem: Exception
) -> None:
    internet.engine.available = True
    internet.problem = problem
    made = studio.making.make(house)
    assert made.rendered.recorded == (0, 1, 2)
    assert made.rendered.checks.skipped > 0
    assert made.rendered.checks.passed == 0
    assert any("were not compared with the text" in warning for warning in made.warnings)
    assert internet.heard == 0

    # Still no connection: nothing is done twice, and nothing goes wrong.
    again = studio.making.make(house)
    assert (again.rendered.recorded, again.rendered.checked) == ((), ())

    internet.problem = None
    assert all(chapter.waits_for_check for chapter in studio.details.chapters(house))
    assert lines(studio, house)[0].startswith("The listening model")
    caught_up = studio.making.make(house)
    assert caught_up.rendered.checked == (0, 1, 2)
    assert (caught_up.rendered.recorded, caught_up.rendered.remixed) == ((), ())
    assert caught_up.rendered.summary.startswith("Checked 3 chapters")
    assert internet.heard == 3
    assert caught_up.rendered.checks.passed > 0
    assert not any("not compared" in warning for warning in caught_up.warnings)
    assert not any(chapter.waits_for_check for chapter in studio.details.chapters(house))


def test_somebody_offline_is_told_what_will_be_missing(
    studio: Studio, internet: Internet, house: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    internet.engine.available = True
    monkeypatch.setenv("RECITARA_OFFLINE", "1")
    coming = studio.making.will_fetch(house, JobKind.MAKE)
    assert coming.downloads == ()
    assert [note.partition(":")[0] for note in coming.notes[:1]] == [
        "The lines will not be compared with the page"
    ]
    assert "makes sounds of its own instead" in coming.notes[1]


def test_what_can_be_fetched_in_advance_is_listed_with_its_state(
    studio: Studio, internet: Internet
) -> None:
    found = {item.id: item for item in studio.downloads.in_advance()}
    assert list(found) == ["tones", "listening", "sounds", "catalogue"]
    assert not found["tones"].here
    assert found["catalogue"].here
    assert studio.downloads.engine_meant("voices") == "tones"
    studio.downloads.fetch("listening")
    assert internet.fetched == ["listening"]
    with pytest.raises(NotFoundError, match=r"nothing called “sound” to download\. There are: voi"):
        studio.downloads.fetch("sound")


# --- On the command line -------------------------------------------------------------------


@pytest.fixture
def run(make_run: Callable[..., Run], internet: Internet) -> Run:
    return make_run(internet.engine, ToneEngine("beeps"), **internet.tools())


def test_a_script_is_told_and_not_asked(run: Run, internet: Internet, book_file: Path) -> None:
    made = run("make", book_file, "--json")
    assert "it has to be downloaded:\n  The voices of Tones, 354 MB from" in made.stderr
    assert "Download these now?" not in made.stderr
    assert internet.fetched == ["tones", "listening"]
    assert "downloaded" not in run("make", book_file, "--json").stderr


@pytest.fixture
def somebody(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(command, "_somebody_is_there", lambda _: True)


@pytest.mark.usefixtures("somebody")
def test_somebody_at_the_terminal_is_asked_once(
    run: Run, internet: Internet, book_file: Path
) -> None:
    refused = run("make", book_file, stdin="n\n")
    assert refused.exit_code == 1
    assert internet.fetched == []
    assert "Download these now? [Y/n]" in refused.stderr
    assert "--set engine=beeps" in refused.stderr
    assert "--set soundscape.enabled=off" in refused.stderr
    assert "RECITARA_OFFLINE=1" in refused.stderr
    agreed = run("make", book_file, stdin="\n")
    assert agreed.exit_code == 3, "one line of the test book fails its check"
    assert internet.fetched == ["tones", "listening"]
    assert "Download these now?" not in run("make", book_file, "--yes").stderr


def test_everything_can_be_fetched_in_advance(run: Run, internet: Internet) -> None:
    listed = ok(run("download"))
    assert "354 MB" in listed
    assert "huggingface.co and github.com" in listed
    assert "On this computer now: the voices of Tones." in ok(run("download", "voices"))
    ok(run("download", "all"))
    assert internet.fetched == ["tones", "listening", "sounds"]
    assert "Everything is on this computer already" in ok(run("download", "all"))
    unknown = run("download", "everything")
    assert unknown.exit_code == 1
    assert "nothing called “everything” to download" in unknown.stderr


def test_one_server_that_refuses_does_not_keep_the_rest_away(run: Run, internet: Internet) -> None:
    internet.refuses = {"listening"}
    partly = run("download", "all")
    assert partly.exit_code == 1
    assert internet.fetched == ["tones", "sounds"]
    assert "Could not download listening: the server asks for a pause." in partly.stderr


def test_the_doctor_tells_installed_from_ready(
    run: Run, internet: Internet, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = ok(run("doctor"))
    assert "voices not downloaded yet: Tones (354 MB from huggingface.co and github.com)" in before
    assert "installed, model not downloaded yet (148 MB from huggingface.co)" in before
    internet.fetched.append("listening")
    assert "ready: ears" in ok(run("doctor"))
    monkeypatch.setenv("RECITARA_OFFLINE", "1")
    assert "Recitara is set to stay offline" in ok(run("doctor"))


@pytest.mark.usefixtures("somebody")
def test_an_engine_says_what_it_brings_before_it_is_installed(run: Run, internet: Internet) -> None:
    refused = run("engines", "install", "tones", stdin="n\n")
    assert refused.exit_code == 1
    assert "  The voices of Tones, 354 MB from huggingface.co and github.com" in refused.stderr
    assert "Download it now?" in refused.stderr
    assert "Nothing was downloaded." in refused.stderr
    assert "engines` shows which are ready" in refused.stderr
    assert internet.fetched == []
    ok(run("engines", "install", "tones", "--yes"))
    assert internet.fetched == ["tones"]
    assert "downloaded" not in run("engines", "install", "tones").stderr, "it is here by now"


@pytest.mark.usefixtures("somebody")
def test_what_is_fetched_by_name_is_not_asked_about_but_said(run: Run, internet: Internet) -> None:
    fetched = run("download", "listening")
    assert "  The listening model, 148 MB from huggingface.co" in fetched.stderr
    assert "now?" not in fetched.stderr
    assert internet.fetched == ["listening"]


@pytest.mark.usefixtures("somebody")
def test_the_first_search_says_what_it_fetches_and_later_ones_do_not_ask(
    make_run: Callable[..., Run], internet: Internet
) -> None:
    first = Download(
        id="catalogue",
        name="the catalogue of Project Gutenberg",
        size_mb=5.6,
        hosts=("www.gutenberg.org",),
    )
    now = [first]
    run = make_run(internet.engine, **{**internet.tools(), "catalogue": lambda: now[0]})
    refused = run("gutenberg", "search", "canterville", stdin="n\n")
    assert refused.exit_code == 1
    assert "  The catalogue of Project Gutenberg, 6 MB from www.gutenberg.org" in refused.stderr
    assert "books are fetched by their number" in refused.stderr
    assert "14522" in ok(run("gutenberg", "search", "canterville", stdin="y\n"))
    now[0] = first.model_copy(update={"here": True})
    assert run("gutenberg", "search", "canterville").stderr.startswith("Next:")
    now[0] = first.model_copy(update={"here": True, "state": "It is more than a week old"})
    renewed = run("gutenberg", "search", "canterville")
    assert "It is more than a week old: 6 MB from www.gutenberg.org." in renewed.stderr
    assert "now?" not in renewed.stderr


def test_a_sound_says_whom_it_comes_from_before_it_is_fetched(run: Run, tmp_path: Path) -> None:
    heard = run("script", "try-sound", "wind", "--out", tmp_path / "wind.wav")
    before, after = heard.stderr.splitlines()
    assert before.startswith("Downloading the recording, 12 MB from huggingface.co")
    assert after == "Wind – très léger, CC0."
