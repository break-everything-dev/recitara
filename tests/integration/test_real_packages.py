"""The real packages, joined: from a text file to an audio file, without a single fake feature.

Only what needs downloads is left out: the voice is eSpeak, the ears hear what the engine was
asked to say, and all sounds are synthetic. That is where words would get lost between
packages that are each fine on their own.
"""

import re
import shutil
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
import soundfile

from recitara.contract.services import Preferences
from recitara.domain.cast import NARRATOR_ID, VoicePhase
from recitara.domain.clip import AudioClip
from recitara.domain.evidence import Attributed, Basis
from recitara.ports import HeardWord, SpeechEngine, SpeechRequest
from recitara.project.config import ConfigStore
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio
from recitara.project.toolbox import Toolbox
from recitara.speechtext import to_words
from recitara.tts import registry

pytestmark = pytest.mark.skipif(
    not (shutil.which("espeak-ng") and shutil.which("ffmpeg")),
    reason="needs the programs espeak-ng and ffmpeg",
)

BOOK = """CHAPTER I

Alice walked into the forest at noon. The leaves rustled.

“Who is there?” asked Alice. “Mr. Otis, is it you?”

“Only the wind,” said Tom. “It is 5 o'clock.”

CHAPTER II

“Nobody will ever find us here,” whispered Alice.
"""

LETTER = """CHAPTER I

I was born in the year 1801, and I remember the house well.

“You are late, John,” said my mother.

I said nothing at all.
"""


class Talker:
    """The real engine, noting what it is asked to say."""

    def __init__(self, engine: SpeechEngine) -> None:
        self._engine = engine
        limits = engine.info.capabilities.model_copy(update={"parallel_requests": 1})
        self.info = engine.info.model_copy(update={"capabilities": limits})
        self.said: list[str] = []
        self.unheard: list[str] = []

    def __getattr__(self, name: str) -> object:
        return getattr(self._engine, name)

    def synthesise(self, request: SpeechRequest) -> AudioClip:
        self.said.append(request.text)
        self.unheard.append(request.text)
        return self._engine.synthesise(request)


class HonestEars:
    """Hears exactly what was said, evenly spread over the clip."""

    name = "honest"

    def __init__(self, talker: Talker) -> None:
        self._talker = talker

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> list[HeardWord]:
        words = " ".join(self._talker.unheard).split()
        self._talker.unheard.clear()
        step = clip.duration_s / max(1, len(words))
        return [HeardWord(w, i * step, (i + 1) * step) for i, w in enumerate(words)]


@pytest.fixture
def talker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Talker:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    return Talker(registry.get_engine("espeak"))


@pytest.fixture
def studio(tmp_path: Path, talker: Talker) -> Iterator[Studio]:
    config = ConfigStore(tmp_path / "home" / "config.json", environ={})
    config.update(Preferences(engine="espeak", allow_sound_download=False))
    tools = replace(
        Toolbox(),
        get_engine=lambda _, language="": talker,
        create_recogniser=lambda _: HonestEars(talker),
    )
    studio = Studio(ProjectStore(tmp_path / "home" / "projects"), config, tools)
    yield studio
    studio.close()


def make(studio: Studio, folder: Path, name: str, text: str) -> str:
    file = folder / name
    file.write_text(text, encoding="utf-8")
    project = studio.intake.from_paths([file])
    studio.reading.analyse(project.id, provider="none")
    return project.id


def test_a_book_goes_through_all_packages_and_back_again(
    studio: Studio, talker: Talker, tmp_path: Path
) -> None:
    book = make(studio, tmp_path, "forest.txt", BOOK)
    cast = studio.casts.get(book)
    assert {"alice", "tom", NARRATOR_ID} <= {c.id for c in cast.characters}
    assert studio.details.get(book).stages.cast.done

    # The user gives Alice a later stage of life, and hears an owl where there was none.
    alice = next(c for c in cast.characters if c.id == "alice")
    old = alice.design.model_copy(update={"age": Attributed(value=80, basis=Basis.USER)})
    later = VoicePhase(label="Old", chapter=1, paragraph=0, design=old, voices=alice.voices)
    alice = studio.casts.replace_character(book, alice.model_copy(update={"phases": (later,)}))
    assert alice.phases[0].voices["espeak"] != alice.voices["espeak"]
    text = studio.store.open(book).chapter(1).text
    studio.sounds.add_cue(book, 1, at=len(text) - 10, until=len(text) - 1, sound="owl hooting")
    script = studio.scripts.get(book, 1)
    studio.reading.analyse(book, provider="none")
    again = next(c for c in studio.casts.get(book).characters if c.id == "alice")
    assert (again.voices, again.phases) == (alice.voices, alice.phases)
    assert studio.scripts.get(book, 1) == script

    outcome = studio.production.render(book)
    assert outcome.recorded == (0, 1)
    assert (outcome.checks.failed, outcome.checks.skipped) == (0, 0)
    pages = " ".join(chapter.text for chapter in studio.store.open(book).book().chapters)
    assert sorted(to_words(" ".join(talker.said))) == sorted(to_words(pages))
    assert studio.production.render(book).recorded == ()

    exported = studio.publishing.export(book)
    audio = [file for file in exported.files if file.endswith(".mp3")]
    assert len(audio) == 2
    assert soundfile.info(studio.store.open(book).audio_path(0)).duration > 5
    assert (Path(audio[0]).parent / "credits.txt").read_text(encoding="utf-8").count(
        "Rustling leaves"
    ) == 1

    # The next book of the series knows Alice, as she was at the end.
    sequel = make(studio, tmp_path, "sequel.txt", BOOK.replace("noon", "dusk"))
    studio.casts.import_project(sequel, book)
    returned = studio.casts.get(sequel).get("alice")
    assert returned is not None
    assert returned.voices["espeak"] == alice.phases[0].voices["espeak"]
    assert studio.production.render(sequel).checks.failed == 0


def test_a_story_told_in_the_first_person_finishes_casting(studio: Studio, tmp_path: Path) -> None:
    book = make(studio, tmp_path, "letter.txt", LETTER)
    cast = studio.casts.get(book)
    teller = next(c.id for c in cast.characters if c.id != NARRATOR_ID)
    studio.casts.replace(book, cast.model_copy(update={"narrator_is": teller}))
    narrator = next(c for c in cast.characters if c.id == NARRATOR_ID)
    silent = narrator.model_copy(update={"voices": {}})
    studio.casts.replace(book, studio.casts.get(book).replace(silent))
    stage = studio.details.get(book).stages.cast
    assert (stage.done, stage.message) == (True, "")

    file = studio.store.open(book).root / "cast.json"
    before = file.stat().st_mtime_ns
    line = studio.scripts.get(book, 0).segments[1].id
    assert studio.listening.preview(book, 0, line).duration_s > 0
    assert studio.listening.audition(book, NARRATOR_ID).clip.duration_s > 0
    assert file.stat().st_mtime_ns == before


@pytest.mark.parametrize(
    ("line", "must_be_said"),
    [
        ("Do not exclude me from P. I shall never be quite happy.", "I shall never be"),
        ("He was a decent chap. I liked him very much indeed.", "chap I liked"),
    ],
)
def test_not_one_word_is_changed_unnoticed(
    studio: Studio, talker: Talker, tmp_path: Path, line: str, must_be_said: str
) -> None:
    book = make(studio, tmp_path, "chap.txt", f"CHAPTER I\n\n{line}\n")
    outcome = studio.production.render(book)
    spoken = " ".join(re.findall(r"[\w']+", " ".join(talker.said)))
    assert must_be_said in spoken or outcome.checks.failed or outcome.checks.warnings
