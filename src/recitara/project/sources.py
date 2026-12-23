"""The files a book is made from, before anybody has read them."""

import hashlib
from collections.abc import Sequence
from pathlib import Path

from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.contract.projects import IngestOptions
from recitara.project.naming import BOOK_EXTENSIONS, is_hidden


def is_book_file(path: Path) -> bool:
    """Tell by the name whether we can read a file."""
    return path.suffix.lower() in BOOK_EXTENSIONS and not is_hidden(path)


def gather(paths: Sequence[Path]) -> tuple[list[tuple[Path, Path]], list[str]]:
    """Expand folders. Return (file, path inside the project) pairs and what was passed over.

    A folder may hold anything, so files that are not books are only noted. A file that was
    named on its own is meant to be read, so there it is an error.
    """
    found: list[tuple[Path, Path]] = []
    passed_over: list[str] = []
    for path in paths:
        if path.is_dir():
            root = path.resolve()
            for file in sorted(p for p in root.rglob("*") if p.is_file()):
                inside = Path(root.name) / file.relative_to(root)
                if is_book_file(file.relative_to(root)):
                    found.append((file, inside))
                elif not is_hidden(file.relative_to(root)):
                    passed_over.append(inside.as_posix())
        elif not path.exists():
            raise NotFoundError(f"There is no file {path}.")
        elif is_book_file(Path(path.name)):
            found.append((path, Path(path.name)))
        else:
            raise nothing_readable([path.name])
    if not found:
        raise nothing_readable([path.name for path in paths])
    names = [relative for _, relative in found]
    if len(set(names)) < len(names):
        raise InvalidChangeError("Two of the files have the same name. Put them in one folder.")
    return found, passed_over


def nothing_readable(names: Sequence[str]) -> InvalidChangeError:
    """Return the error that says which files would have been fine."""
    known = ", ".join(sorted(e.removeprefix(".") for e in BOOK_EXTENSIONS))
    what = f"“{names[0]}” is not" if len(names) == 1 else "None of these files is"
    return InvalidChangeError(f"{what} a book Recitara can read. It reads {known}.")


def origin_of(book: Sequence[Path] | int, options: IngestOptions | None) -> str:
    """Return a digest that is equal for the same book read in the same way.

    ``book`` is the files, or a Project Gutenberg number.
    """
    digest = hashlib.sha256((options or IngestOptions()).model_dump_json().encode())
    if isinstance(book, int):
        digest.update(f"gutenberg:{book}".encode())
        return digest.hexdigest()
    files, _ = gather(book)
    for file, relative in sorted(files, key=lambda pair: pair[1]):
        digest.update(relative.as_posix().encode() + b"\0")
        with file.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()
