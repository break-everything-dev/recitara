"""Where the listening model comes from, and that one which is here is never fetched again."""

import hashlib
import sys
from pathlib import Path
from types import ModuleType

import httpx
import pytest
import respx

from recitara.fetch import DownloadError
from recitara.internet import OfflineError
from recitara.ports import NullProgress
from recitara.validation import RecogniserError, model_files
from recitara.validation.recogniser import fetch_listening_model, listening_model

HUB = "https://huggingface.co/Systran/faster-whisper-"


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty data folder, with a stand-in for the package that may not be installed."""
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))
    monkeypatch.delenv("RECITARA_OFFLINE", raising=False)
    monkeypatch.setattr("importlib.util.find_spec", lambda _: object())
    return tmp_path


@pytest.fixture
def library(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str | None, bool]]:
    """The part of faster-whisper that fetches models: it knows none and has nothing."""
    asked: list[tuple[str, str | None, bool]] = []

    def download_model(
        name: str, *, cache_dir: str, revision: str | None = None, local_files_only: bool = False
    ) -> str:
        asked.append((name, revision, local_files_only))
        if local_files_only:
            raise FileNotFoundError(name)
        if name == "base.eng":
            raise ValueError("Invalid model size")
        return cache_dir

    class RepositoryNotFoundError(OSError):
        pass

    for name in ("faster_whisper", "huggingface_hub"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    utils = ModuleType("faster_whisper.utils")
    utils.download_model = download_model  # type: ignore[attr-defined]
    errors = ModuleType("huggingface_hub.errors")
    errors.RepositoryNotFoundError = RepositoryNotFoundError  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper.utils", utils)
    monkeypatch.setitem(sys.modules, "huggingface_hub.errors", errors)
    return asked


def published(monkeypatch: pytest.MonkeyPatch, name: str) -> respx.Route:
    """Serve small files in the place of a model, and expect their digests."""
    model = model_files._MODELS[name]
    digests = {file: hashlib.sha256(file.encode()).hexdigest() for file in model.files}
    smaller = model_files._Model(model.revision, model.size_mb, digests)
    monkeypatch.setitem(model_files._MODELS, name, smaller)
    return respx.get(url__startswith=f"{HUB}{name}/resolve/{model.revision}/").mock(
        side_effect=lambda request: httpx.Response(
            200, content=request.url.path.rsplit("/", 1)[1].encode()
        )
    )


@respx.mock
def test_the_usual_model_is_fetched_once_at_a_fixed_revision(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    route = published(monkeypatch, "base.en")
    before = listening_model()
    assert before is not None
    assert (before.here, before.amount) == (False, "148 MB from huggingface.co")
    fetch_listening_model()
    assert route.call_count == 4
    assert (home / "models" / "listening" / "base.en" / "model.bin").exists()
    after = listening_model()
    assert after is not None
    assert after.here
    fetch_listening_model()
    assert route.call_count == 4


@respx.mock
def test_a_model_with_other_files_than_we_know_is_refused(home: Path) -> None:
    respx.get(url__startswith=HUB).respond(content=b"something else")
    with pytest.raises(DownloadError, match="arrived damaged"):
        fetch_listening_model()
    assert model_files.find_model("base.en") is None


@respx.mock
def test_other_languages_have_a_model_of_their_own(monkeypatch: pytest.MonkeyPatch) -> None:
    published(monkeypatch, "base")
    fetch_listening_model("auto", "de-AT")
    german, english = listening_model("auto", "de"), listening_model("auto", "en-GB")
    assert german is not None
    assert english is not None
    assert (german.here, english.here) == (True, False)


@respx.mock
@pytest.mark.parametrize("name", ["base.en", "small.en"])
def test_a_copy_from_before_goes_on_being_used(
    home: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    kept = home / "models" / f"models--Systran--faster-whisper-{name}" / "snapshots" / "abc"
    kept.mkdir(parents=True)
    (kept / "model.bin").write_bytes(b"weights")
    monkeypatch.setenv("RECITARA_OFFLINE", "1")
    assert model_files.fetch_model(name, NullProgress()) == kept


def test_a_known_model_is_asked_for_at_a_fixed_revision(
    library: list[tuple[str, str | None, bool]],
) -> None:
    fetch_listening_model("turbo")
    fetch_listening_model("somebody/whisper-of-their-own")
    wanted = [(name, revision) for name, revision, local in library if not local]
    assert wanted == [
        ("turbo", "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"),
        ("somebody/whisper-of-their-own", None),
    ]


@pytest.mark.usefixtures("library")
def test_a_name_that_means_nothing_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(RecogniserError, match=r"no listening model called “base\.eng”"):
        fetch_listening_model("base.eng")
    monkeypatch.setenv("RECITARA_OFFLINE", "1")
    with pytest.raises(OfflineError, match="did not download the listening model medium"):
        fetch_listening_model("medium")


def test_a_folder_of_ones_own_will_do(tmp_path: Path) -> None:
    (tmp_path / "mine").mkdir()
    assert model_files.find_model(str(tmp_path / "mine")) is None
    (tmp_path / "mine" / "model.bin").write_bytes(b"weights")
    assert model_files.fetch_model(str(tmp_path / "mine"), NullProgress()) == tmp_path / "mine"
