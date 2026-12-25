"""Whoever reads about Recitara learns that the services it names are not behind it."""

from pathlib import Path

import pytest

from recitara.about import INDEPENDENCE

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize("page", ["README.md", "docs/licensing.md"])
def test_the_documents_say_the_same_as_the_program(page: str) -> None:
    text = " ".join((ROOT / page).read_text(encoding="utf-8").split())
    assert INDEPENDENCE in text
