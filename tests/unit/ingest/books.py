"""Small hand-written books that reproduce the quirks of real ones."""

import zipfile
from pathlib import Path

from recitara.domain.book import Book, Chapter, OmissionReason, ParagraphKind

PROSE = (
    "The house stood at the end of the lane, and nobody who passed it after dark cared to\n"
    "look up at the windows, for it was said that a light moved there when the place was\n"
    "locked and empty, and that it paused at each pane as if somebody were counting."
)
FLOWED = " ".join(PROSE.split("\n"))


def write(folder: Path, name: str, content: str | bytes) -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode() if isinstance(content, str) else content)
    return path


def gutenberg(body: str, title: str = "The Lane", author: str = "A. Writer") -> str:
    return (
        f"The Project Gutenberg eBook of {title}\n\nTitle: {title}\n\nAuthor: {author}\n\n"
        "Language: English\n\nOther information and formats: www.gutenberg.org/ebooks/99\n\n"
        f"*** START OF THE PROJECT GUTENBERG EBOOK {title.upper()} ***\n\n{body}\n\n"
        f"*** END OF THE PROJECT GUTENBERG EBOOK {title.upper()} ***\n\nSmall print.\n"
    )


def zipped(path: Path, members: dict[str, str | bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return path


def titles(book: Book) -> list[str]:
    return [chapter.title for chapter in book.chapters]


def paragraphs(chapter: Chapter) -> list[str]:
    return [chapter.slice(p.start, p.end) for p in chapter.paragraphs]


def of_kind(book: Book, kind: ParagraphKind) -> list[str]:
    return [c.slice(p.start, p.end) for c in book.chapters for p in c.paragraphs if p.kind is kind]


def omitted(book: Book, reason: OmissionReason) -> str:
    return "\n".join(o.text for o in book.omissions if o.reason is reason)


def spoken(book: Book) -> str:
    return "\n\n".join(chapter.text for chapter in book.chapters)
