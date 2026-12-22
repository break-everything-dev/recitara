"""A studio with real files and fake features."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from studio_fakes import BOOK, ToneEngine, toolbox

from recitara.project.config import ConfigStore
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio

MakeStudio = Callable[..., Studio]


@pytest.fixture
def make_studio(tmp_path: Path) -> Iterator[MakeStudio]:
    """Build studios that share one data folder, as after a restart."""
    made: list[Studio] = []

    def make(*engines: ToneEngine, **replaced: object) -> Studio:
        home = tmp_path / "home"
        studio = Studio(
            ProjectStore(home / "projects"),
            ConfigStore(home / "config.json", environ={}),
            toolbox(*engines, **replaced),
        )
        made.append(studio)
        return studio

    yield make
    for studio in made:
        studio.close()


@pytest.fixture
def book_file(tmp_path: Path) -> Path:
    path = tmp_path / "The_House.txt"
    path.write_text(BOOK, encoding="utf-8")
    return path
