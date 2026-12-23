"""What Project Gutenberg adds to a plain-text book: licence, pictures, notes, page numbers."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from recitara.contract.projects import IngestOptions
from recitara.domain.book import OmissionReason
from recitara.ingest.headings import KEYWORD_LINE

_START = re.compile(r"^\*{3} ?START OF (THE|THIS) PROJECT GUTENBERG.*$", re.I)
_END = re.compile(
    r"^(\*{3} ?END OF (THE|THIS) PROJECT GUTENBERG|End of (the )?Project Gutenberg)", re.I
)
_PAGE = re.compile(r"\[(?:Pg|Page|p\.)\s*[\divxl]+\]|\{\d{1,4}\}", re.I)
_BRACKET = re.compile(
    r"\[(Illustration|Picture(?=[:\]])|Footnote|Transcriber|Sidenote: Transcriber)", re.I
)
_ANCHOR = re.compile(r"\[(?:\d{1,3}|[A-Z])\]")
_HEADER = {"title": "Title", "author": "Author", "language": "Language", "translator": "Translator"}

Cut = tuple[int, int, OmissionReason]


@dataclass
class Licence:
    """Where the book itself begins and ends, as line numbers ``[first, last)``."""

    first: int
    last: int
    metadata: dict[str, str]


def find_licence(lines: list[str]) -> Licence:
    """Locate the Gutenberg header and footer; without them the whole file is the book."""
    first, last = 0, len(lines)
    metadata: dict[str, str] = {}
    start = next((i for i, line in enumerate(lines) if _START.match(line)), None)
    if start is not None:
        # The marker wraps onto a second line when the title is long.
        first = start + 1
        if not lines[start].rstrip().endswith("***"):
            while first < len(lines) and not lines[first - 1].rstrip().endswith("***"):
                first += 1
        for line in lines[:start]:
            for key, label in _HEADER.items():
                if line.startswith(label + ":"):
                    metadata[key] = line.split(":", 1)[1].strip()
        if match := re.search(r"www\.gutenberg\.org/ebooks/(\d+)", "\n".join(lines[:start])):
            metadata["source_url"] = f"https://www.gutenberg.org/ebooks/{match[1]}"
    end = next((i for i in range(first, len(lines)) if _END.match(lines[i])), None)
    if end is not None:
        last = end
    return Licence(first, last, metadata)


def find_cuts(body: str, options: IngestOptions) -> list[Cut]:
    """Spans of ``body`` that are not to be read, in order and not overlapping."""
    cuts: list[Cut] = [(*m.span(), OmissionReason.PAGE_NUMBER) for m in _PAGE.finditer(body)]
    has_footnotes = False
    for match in _BRACKET.finditer(body):
        end = _closing(body, match.start())
        if end is None:
            continue
        kind = match[1].lower()
        if kind in ("illustration", "picture"):
            cuts += _illustration(body, match.start(), end, options.read_captions)
        elif kind == "footnote":
            has_footnotes = True
            if not options.read_footnotes:
                cuts.append((match.start(), end, OmissionReason.FOOTNOTE))
        else:
            cuts.append((match.start(), end, OmissionReason.TRANSCRIBER_NOTE))
    if has_footnotes and not options.read_footnotes:
        cuts += [(*m.span(), OmissionReason.FOOTNOTE) for m in _ANCHOR.finditer(body)]
    return list(_disjoint(sorted(cuts, key=lambda cut: (cut[0], -cut[1]))))


def _closing(body: str, start: int) -> int | None:
    depth = 0
    for match in re.compile(r"[\[\]]").finditer(body, start, start + 6000):
        depth += 1 if match[0] == "[" else -1
        if depth == 0:
            return match.end()
    return None


def _illustration(body: str, start: int, end: int, read_captions: bool) -> Iterator[Cut]:
    """The bracket around a picture. A chapter heading drawn into the picture survives."""
    reason = OmissionReason.ILLUSTRATION
    if read_captions:
        opening = re.compile(r"\[(?:Illustration|Picture):?", re.I).match(body, start)
        if opening and body[opening.end() : end - 1].strip():
            yield start, opening.end(), reason
            yield end - 1, end, reason
        else:
            yield start, end, reason
        return
    done = start
    for line in re.compile(r"[^\n]+").finditer(body, start, end):
        heading = line[0].rstrip("] ").strip()
        if KEYWORD_LINE.fullmatch(heading) and line.start() > start:
            at = line.start() + line[0].index(heading)
            yield done, at, reason
            done = at + len(heading)
    yield done, end, reason


def _disjoint(cuts: list[Cut]) -> Iterator[Cut]:
    covered = 0
    for start, end, reason in cuts:
        if start >= covered:
            yield start, end, reason
            covered = end
