"""What is left out of the reading, and how to say why."""

from collections import defaultdict
from collections.abc import Iterable
from typing import NamedTuple

from recitara.domain.book import Omission, OmissionReason


class Reason(NamedTuple):
    """A heading, and a sentence why."""

    title: str
    why: str


REASONS = {
    OmissionReason.LICENCE_BOILERPLATE: Reason(
        "Licence text",
        "Legal notes added by the publisher of the file. They are not part of the book.",
    ),
    OmissionReason.TABLE_OF_CONTENTS: Reason("Table of contents", "Lists of chapters or pictures."),
    OmissionReason.ILLUSTRATION: Reason(
        "Captions of pictures", "They describe something you cannot see."
    ),
    OmissionReason.PAGE_NUMBER: Reason(
        "Page numbers", "Running heads and numbers of the printed pages."
    ),
    OmissionReason.FOOTNOTE: Reason("Footnotes", "Notes would interrupt the story."),
    OmissionReason.MARKUP: Reason("Markup", "Codes that belong to the file, not to the text."),
    OmissionReason.TITLE_PAGE: Reason(
        "Title page", "Title, author and publisher, as printed in the book."
    ),
    OmissionReason.SKIPPED_FILE: Reason(
        "Files that could not be read",
        "They were among the files you chose. Convert them to text or EPUB to include them.",
    ),
    OmissionReason.TRANSCRIBER_NOTE: Reason(
        "Notes by the transcriber", "Written by whoever typed the book."
    ),
    OmissionReason.EXCLUDED_BY_USER: Reason(
        "Left out by you", "Chapters you chose not to have read."
    ),
}


def group_omissions(omissions: Iterable[Omission]) -> list[tuple[OmissionReason, list[Omission]]]:
    """Return what was left out by reason, the most frequent first."""
    groups: dict[OmissionReason, list[Omission]] = defaultdict(list)
    for omission in omissions:
        groups[omission.reason].append(omission)
    return sorted(groups.items(), key=lambda group: -len(group[1]))
