"""Every character of a text file is either read or reported as left out."""

import re
from pathlib import Path

import pytest
from books import PROSE, gutenberg, spoken, write

from recitara.contract.projects import IngestOptions
from recitara.domain.book import Book
from recitara.ingest import load_book

MESSY = gutenberg(
    f"""Produced by some volunteers

[Illustration:

   THE [OLD] HOUSE
]

THE LANE

by A. Writer

London

CONTENTS

 I.  The Door
 II. The Stair




I.  The Door

[Illustration]

{PROSE} {{12}}

She said it was _very_ strange,[1] and =quite= impossible. [Pg 13]

[Footnote 1: Or so she claimed.]

* * *

    Come down, come down,
    The night is brown,
    And all the town
    Is sleeping.




II.  The Stair

{PROSE}

[Transcriber's Note: A comma was added.]

THE END"""
)


def squeeze(text: str) -> str:
    return re.sub(r"[\s_=]", "", text)


def assert_accounted_for(source: str, book: Book) -> None:
    """Walk the source: what comes next must be read next, or be a recorded omission."""
    remaining = squeeze(source)
    read = squeeze(spoken(book))
    left_out = [squeeze(o.text) for o in book.omissions]
    at = 0
    while remaining:
        skipped = next((t for t in left_out if remaining.startswith(t)), None)
        if skipped is not None:
            left_out.remove(skipped)
            remaining = remaining[len(skipped) :]
            continue
        assert read[at : at + 1] == remaining[0], f"lost near {remaining[:60]!r}"
        at += 1
        remaining = remaining[1:]
    assert at == len(read), "text was invented"
    assert not left_out, f"reported but not in the source: {left_out}"


@pytest.mark.parametrize(
    "options",
    [IngestOptions(), IngestOptions(read_footnotes=True), IngestOptions(read_captions=True)],
)
def test_every_character_is_read_or_reported_in_order(
    tmp_path: Path, options: IngestOptions
) -> None:
    book = load_book([write(tmp_path, "lane.txt", MESSY)], options=options)
    assert_accounted_for(MESSY, book)


@pytest.mark.parametrize(
    "source",
    [
        f"Chapter 1\n\n{PROSE}\n\nChapter 2\n\n{PROSE}\n",
        f"{PROSE}\n",
        "I\n\nI\n\nI do.\n",
        "CONTENTS\n\nOne\n\nTwo\n",
        "A TITLE\n\nby Someone\n",
    ],
)
def test_plain_files_of_any_shape_lose_nothing(tmp_path: Path, source: str) -> None:
    assert_accounted_for(source, load_book([write(tmp_path, "b.txt", source)]))
