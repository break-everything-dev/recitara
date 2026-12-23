"""EPUB: the spine gives the order, the contents file the titles."""

import posixpath
import re
import zipfile
from collections.abc import Callable
from pathlib import Path
from urllib.parse import unquote

from lxml import etree

from recitara.contract.projects import IngestOptions
from recitara.ingest.archive import joined, local, member, open_zip, xml
from recitara.ingest.document import Document
from recitara.ingest.html import parse_html
from recitara.ports import RecitaraError


class _Package:
    """The parts of the OPF file that matter."""

    def __init__(self, archive: zipfile.ZipFile) -> None:
        container = xml(member(archive, "META-INF/container.xml"), "container.xml")
        paths = [n.get("full-path", "") for n in local(container, "rootfile")]
        if not paths:
            raise RecitaraError("This EPUB does not say where its contents are.")
        self.path = paths[0]
        self.root = xml(member(archive, self.path), self.path)
        self.items = {item.get("id", ""): item for item in local(self.root, "item")}

    def resolve(self, href: str, base: str = "") -> str:
        folder = posixpath.dirname(base or self.path)
        return posixpath.normpath(posixpath.join(folder, unquote(href)))

    def dc(self, name: str) -> str:
        found = local(self.root, name)
        return joined(found[0]) if found else ""


def _contents(archive: zipfile.ZipFile, package: _Package) -> list[tuple[str, str, str]]:
    """``(document, anchor, title)`` for every entry of the navigation file or the NCX."""
    nav = next(
        (i for i in package.items.values() if "nav" in i.get("properties", "").split()), None
    )
    ncx = next(
        (i for i in package.items.values() if i.get("media-type", "").endswith("dtbncx+xml")),
        None,
    )
    entries: list[tuple[str, str]] = []
    if nav is not None:
        path = package.resolve(nav.get("href", ""))
        root = xml(member(archive, path), path)
        lists = local(root, "nav")
        for link in local(lists[0], "a") if lists else []:
            entries.append((link.get("href", ""), joined(link)))
    elif ncx is not None:
        path = package.resolve(ncx.get("href", ""))
        root = xml(member(archive, path), path)
        for point in local(root, "navPoint"):
            targets, labels = local(point, "content"), local(point, "navLabel")
            if targets and labels:
                entries.append((targets[0].get("src", ""), joined(labels[0])))
    else:
        return []
    found = []
    for href, title in entries:
        document, _, anchor = href.partition("#")
        found.append((package.resolve(document, path), anchor, title))
    return found


class EpubReader:
    """Reads ``.epub`` files."""

    suffixes: tuple[str, ...] = (".epub",)

    def read(self, data: bytes, name: str, options: IngestOptions) -> Document:
        """Read one EPUB in spine order."""
        with open_zip(data, name) as archive:
            if "META-INF/encryption.xml" in archive.namelist() and _has_drm(archive):
                raise RecitaraError(f"{name} is copy-protected (DRM) and cannot be read.")
            package = _Package(archive)
            contents = _contents(archive, package)
            book = Document()
            for unit, reference in enumerate(local(package.root, "itemref")):
                item = package.items.get(reference.get("idref", ""))
                if item is None or "nav" in item.get("properties", "").split():
                    continue
                path = package.resolve(item.get("href", ""))
                part, anchors = parse_html(member(archive, path), f"{name}!/{path}", options)
                for document, anchor, title in contents:
                    at = anchors.get(anchor) if anchor else 0
                    if document == path and at is not None and at < len(part.blocks):
                        part.blocks[at].nav_title = title
                part.metadata = {}
                book.extend(part, unit)
            book.metadata = _metadata(package)
        return book


def _metadata(package: _Package) -> dict[str, str]:
    values = {
        "title": package.dc("title"),
        "author": package.dc("creator"),
        "language": package.dc("language"),
        "description": re.sub(r"<[^>]+>", " ", package.dc("description")).strip(),
    }
    identifier = package.dc("identifier")
    if "gutenberg.org" in identifier:  # its date is the upload date, not the book's
        values["source_url"] = identifier
    else:
        values["year"] = package.dc("date")[:4]
    for meta in local(package.root, "meta"):
        kind = meta.get("name") or meta.get("property") or ""
        value = meta.get("content") or (meta.text or "")
        if kind in ("calibre:series", "belongs-to-collection"):
            values["series"] = value.strip()
        elif kind in ("calibre:series_index", "group-position"):
            values["series_index"] = value.strip().removesuffix(".0")
    return {key: value for key, value in values.items() if value}


def _has_drm(archive: zipfile.ZipFile) -> bool:
    """Font obfuscation also uses ``encryption.xml``; encrypted pages are the real thing."""
    root = xml(member(archive, "META-INF/encryption.xml"), "encryption.xml")
    targets = [n.get("URI", "") for n in local(root, "CipherReference")]
    return any(uri.lower().endswith(("html", "htm", ".xml")) for uri in targets)


def extract_cover(path: Path) -> bytes | None:
    """Return the cover picture of an EPUB, or ``None`` if it has none."""
    with open_zip(path.read_bytes(), path.name) as archive:
        package = _Package(archive)
        images = [i for i in package.items.values() if i.get("media-type", "").startswith("image/")]
        named = next(
            (m.get("content") for m in local(package.root, "meta") if m.get("name") == "cover"),
            None,
        )
        rules: tuple[Callable[[etree._Element], bool], ...] = (
            lambda i: "cover-image" in i.get("properties", "").split(),
            lambda i: i.get("id") == named,
            lambda i: "cover" in i.get("href", "").lower(),
        )
        # ``is not None``: an element without children counts as false.
        chosen = next((i for rule in rules for i in images if rule(i)), None)
        if chosen is None:
            return None
        return member(archive, package.resolve(chosen.get("href", "")))
