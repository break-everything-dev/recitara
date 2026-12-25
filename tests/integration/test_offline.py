"""Set to stay offline, Recitara makes a whole audiobook without a single request.

The real packages do the work, and Python itself refuses every way to another computer. Whoever
tries one all the same is noted, even if they do not mind the refusal.
"""

import shutil
import sys
from collections.abc import Iterator
from dataclasses import replace
from ipaddress import ip_address
from pathlib import Path
from typing import Any

import pytest

from key_vaults import Drawer
from recitara.contract.services import Preferences
from recitara.internet import OfflineError
from recitara.project.config import ConfigStore
from recitara.project.studio import Studio
from recitara.project.toolbox import Toolbox
from recitara.tts import registry

BOOK = """CHAPTER I

Alice walked into the forest at noon. The leaves rustled, and it rained.

“Who is there?” asked Alice. A dog barked.

“Only the wind,” said Tom.
"""

_attempts: list[str] | None = None


def _refuse(event: str, details: tuple[Any, ...]) -> None:
    if _attempts is None or event not in {"socket.connect", "socket.getaddrinfo"}:
        return
    address = details[1] if event == "socket.connect" else details
    host = address[0] if isinstance(address, tuple) else ""  # A path is a socket of this computer.
    host = host.decode() if isinstance(host, bytes) else host
    if host and host != "localhost" and not _is_loopback(host):
        _attempts.append(host)
        raise OSError(f"no way to {host} in this test")


def _is_loopback(host: str) -> bool:
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


sys.addaudithook(_refuse)  # It cannot be taken away again, so it does nothing in other tests.


@pytest.fixture
def attempts() -> Iterator[list[str]]:
    global _attempts
    _attempts = []
    yield _attempts
    _attempts = None


@pytest.fixture
def studio(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, attempts: list[str]
) -> Iterator[Studio]:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("RECITARA_OFFLINE", raising=False)
    registry._all.cache_clear()
    # Its model is not on this computer, and there is no other way to say so yet.
    studio = Studio(
        config=ConfigStore(find_vault=Drawer()),
        tools=replace(Toolbox(), create_recogniser=lambda _: None),
    )
    studio.config.update(Preferences(offline=True))
    yield studio
    studio.close()
    registry._all.cache_clear()


def new_book(studio: Studio, folder: Path) -> str:
    file = folder / "forest.txt"
    file.write_text(BOOK, encoding="utf-8")
    return studio.intake.from_paths([file]).id


@pytest.mark.skipif(
    not (shutil.which("espeak-ng") and shutil.which("ffmpeg")),
    reason="needs the programs espeak-ng and ffmpeg",
)
def test_a_whole_book_is_made_without_a_single_request(
    studio: Studio, attempts: list[str], tmp_path: Path
) -> None:
    book = new_book(studio, tmp_path)
    settings = studio.details.get(book).settings
    assert (settings.engine, settings.soundscape.enabled, settings.validation.enabled) == (
        "auto",
        True,
        True,
    )
    made = studio.making.make(book)
    assert made.rendered.recorded == (0,)
    assert made.rendered.checks.failed == 0
    assert any(name.endswith(".mp3") for name in made.exported.files)
    credits = next(Path(name) for name in made.exported.files if name.endswith("credits.txt"))
    assert "Sounds:" in credits.read_text(encoding="utf-8")
    assert "freesound" not in credits.read_text(encoding="utf-8")
    assert attempts == []


def test_what_needs_the_internet_says_so_instead_of_trying(
    studio: Studio, attempts: list[str], tmp_path: Path
) -> None:
    book = new_book(studio, tmp_path)
    with pytest.raises(OfflineError):
        studio.intake.from_gutenberg(14522)
    with pytest.raises(OfflineError):
        studio.intake.search_gutenberg("canterville")
    studio.config.update(Preferences(offline=True), {"openai": "k", "elevenlabs": "k"})
    with pytest.raises(OfflineError):
        studio.services.models("openai")
    with pytest.raises(OfflineError):
        studio.reading.analyse(book, provider="openai")
    for entry in studio.services.engines():
        if entry.info.tier == "remote" or entry.info.download_mb > 100:
            assert not entry.status.is_at_hand, entry.info.id
    with pytest.raises(OfflineError):
        studio.services.try_engine("elevenlabs", "Hello.")
    assert attempts == []
