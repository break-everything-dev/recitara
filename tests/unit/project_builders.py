"""The smallest book there is, as a project on disk."""

from recitara.domain.book import Book, BookMetadata, Chapter, Paragraph, SourceRef
from recitara.project.folder import Project
from recitara.project.manifest import Manifest
from recitara.project.store import ProjectStore


def book(title: str) -> Book:
    source = SourceRef(file="a.txt", line=1)
    paragraphs = (Paragraph(index=0, start=0, end=6, source=source),)
    chapter = Chapter(index=0, title="One", text="Hello.", paragraphs=paragraphs)
    return Book(metadata=BookMetadata(title=title, author="Ann"), chapters=(chapter,))


def add(store: ProjectStore, title: str = "Emma") -> Project:
    def fill(draft: Project) -> Manifest:
        draft.save_book(book(title))
        return Manifest(id=draft.id, title=title)

    return store.create(fill)
