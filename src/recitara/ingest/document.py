"""The shape every reader produces, before chapters are found."""

from dataclasses import dataclass, field
from typing import Protocol

from recitara.contract.projects import IngestOptions
from recitara.domain.book import Omission, OmissionReason, ParagraphKind, SourceRef


@dataclass
class Block:
    """One paragraph-to-be. ``text`` has line breaks only where they are meant."""

    text: str
    source: SourceRef
    emphasis: list[tuple[int, int]] = field(default_factory=list)
    kind: ParagraphKind = ParagraphKind.BODY
    gap: int = 1
    """Blank lines before it: a clue that a heading is a heading."""
    level: int = 0
    """Heading level given by markup, 0 if the format does not say."""
    nav_title: str = ""
    """Title under which a table of contents file points here."""
    unit: int = 0
    """Which input file or inner document it came from."""


@dataclass
class Document:
    """A file read into blocks, with everything that was left out."""

    blocks: list[Block] = field(default_factory=list)
    omissions: list[tuple[int, Omission]] = field(default_factory=list)
    """Each with its unit, so that they can be listed in reading order."""
    metadata: dict[str, str] = field(default_factory=dict)

    def omit(self, source: SourceRef, text: str, reason: OmissionReason, unit: int = 0) -> None:
        """Record source text that will not be read. Blank text is not worth a record."""
        if text.strip():
            self.omissions.append((unit, Omission(source=source, text=text, reason=reason)))

    def omit_block(self, block: Block, reason: OmissionReason) -> None:
        """Record a whole block as left out."""
        self.omit(block.source, block.text, reason, block.unit)

    def extend(self, other: "Document", unit: int) -> None:
        """Append another document as input number ``unit``."""
        for block in other.blocks:
            block.unit = unit
        self.blocks += other.blocks
        self.omissions += [(unit, omission) for _, omission in other.omissions]
        self.metadata = {**other.metadata, **self.metadata}


class Reader(Protocol):
    """Turns the bytes of one format into a ``Document``."""

    suffixes: tuple[str, ...]

    def read(self, data: bytes, name: str, options: IngestOptions) -> Document:
        """Read ``data``; ``name`` is what ``SourceRef.file`` will say."""
        ...
