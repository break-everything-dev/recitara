"""PDF: pages of positioned lines, turned back into flowing text."""

import io
import logging
import re
from collections import Counter

from pypdf import PdfReader as PyPdf
from pypdf.errors import PyPdfError

from recitara.contract.projects import IngestOptions
from recitara.domain.book import OmissionReason, SourceRef
from recitara.ingest.document import Block, Document
from recitara.ingest.headings import KEYWORD_LINE
from recitara.ingest.layout import is_break, wrap_width
from recitara.ports import RecitaraError

_PAGE_NUMBER = re.compile(r"(page\s+)?[-–— ]*(\d{1,4}|[ivxl]{1,7})[-–— ]*", re.I)
_SPLIT = re.compile(r"([^\W\d_]+)-$")

Line = tuple[int, int, str]  # page, line on the page, text


class PdfReader:
    """Reads ``.pdf`` files that contain text (scans need OCR first)."""

    suffixes: tuple[str, ...] = (".pdf",)

    def read(self, data: bytes, name: str, options: IngestOptions) -> Document:
        """Read one PDF."""
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        try:
            source = PyPdf(io.BytesIO(data))
            if source.is_encrypted and not source.decrypt(""):
                raise RecitaraError(f"{name} needs a password and cannot be read.")
            pages = [page.extract_text() or "" for page in source.pages]
            info = source.metadata
        except (PyPdfError, ValueError) as error:
            raise RecitaraError(f"{name} could not be read as a PDF: {error}") from error
        doc = Document()
        if info:
            for key, value in (("title", info.title), ("author", info.author)):
                if value:
                    doc.metadata[key] = str(value).strip()
        lines = _strip_furniture(pages, name, doc)
        if not any(text for _, _, text in lines):
            raise RecitaraError(f"{name} has no text in it. If it is a scan, run OCR first.")
        doc.blocks = _paragraphs(lines, name)
        return doc


def _strip_furniture(pages: list[str], name: str, doc: Document) -> list[Line]:
    """Drop running headers, footers and page numbers from the edges of each page."""
    split = [[line.strip() for line in page.split("\n")] for page in pages]
    edges = []
    for lines in split:
        filled = [i for i, line in enumerate(lines) if line]
        edges.append(set(filled[:2] + filled[-2:]))
    # A header differs from page to page only in its page number.
    seen = Counter(
        shape
        for lines, edge in zip(split, edges, strict=True)
        for shape in {re.sub(r"\d+", "#", lines[i]) for i in edge}
    )
    often = max(3, len(pages) * 0.4)
    kept: list[Line] = []
    for page, (lines, edge) in enumerate(zip(split, edges, strict=True), 1):
        for number, line in enumerate(lines, 1):
            running = number - 1 in edge and (
                _PAGE_NUMBER.fullmatch(line) or seen[re.sub(r"\d+", "#", line)] >= often
            )
            if running and not KEYWORD_LINE.fullmatch(line):
                where = SourceRef(file=name, line=number, page=page)
                doc.omit(where, line, OmissionReason.PAGE_NUMBER)
            else:
                kept.append((page, number, line))
    return kept


def _paragraphs(lines: list[Line], name: str) -> list[Block]:
    """A paragraph ends at a blank line, a heading, or a short line that ends a sentence."""
    width = wrap_width([text for _, _, text in lines])
    words = Counter(w.casefold() for _, _, t in lines for w in re.findall(r"[^\W\d_]+", t))
    blocks: list[Block] = []
    text, start, gap = "", (1, 1), 3

    def flush() -> None:
        nonlocal text, gap
        if text:
            where = SourceRef(file=name, line=start[1], page=start[0])
            blocks.append(Block(text=text, source=where, gap=gap))
            text, gap = "", 1

    for page, number, line in lines:
        alone = bool(KEYWORD_LINE.fullmatch(line)) or is_break(line) or _is_short_capitals(line)
        if not line:
            flush()
            gap += 1
            continue
        if alone:
            flush()
            gap = max(gap, 2)
        if not text:
            text, start = line, (page, number)
        else:
            text = _join(text, line, words)
        ends = len(line) < 0.75 * width and line.rstrip("\"'”’)").endswith((".", "!", "?", ":"))
        if alone or ends:
            flush()
    flush()
    return blocks


def _is_short_capitals(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return 2 < len(letters) <= 50 and all(c.isupper() for c in letters)


def _join(text: str, line: str, words: Counter[str]) -> str:
    """Join two lines, removing a hyphen only if the book itself writes the word whole."""
    split = _SPLIT.search(text)
    if not split or not line[:1].isalpha():
        return f"{text} {line}"
    head = split[1].casefold()
    tail = re.match(r"[^\W\d_]*", line)
    rest = tail[0].casefold() if tail else ""
    if line[:1].islower() and words[head + rest]:
        return text[:-1] + line
    return text + line
