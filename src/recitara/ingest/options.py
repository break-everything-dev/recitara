"""What the user can choose about reading files."""

from recitara.domain.base import Model


class IngestOptions(Model):
    """Choices about how files are read."""

    chapter_pattern: str = ""
    """Regular expression for chapter headings. Empty means: detect them."""
    read_footnotes: bool = False
    read_captions: bool = False
    title: str = ""
    author: str = ""
