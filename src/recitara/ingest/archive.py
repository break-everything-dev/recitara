"""Reading members of zip-based formats without trusting what they claim."""

import io
import zipfile

from lxml import etree

from recitara.ports import RecitaraError

_LIMIT = 100 * 1024 * 1024


def open_zip(data: bytes, name: str) -> zipfile.ZipFile:
    """Open a zip held in memory."""
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise RecitaraError(f"{name} is damaged and cannot be opened.") from error


def member(archive: zipfile.ZipFile, name: str) -> bytes:
    """Read one member, refusing absurd sizes (a zip bomb would fill the memory)."""
    try:
        info = archive.getinfo(name)
        if info.file_size > _LIMIT:
            raise RecitaraError(f"{name} inside the archive is implausibly large.")
        return archive.read(info)
    except KeyError as error:
        raise RecitaraError(f"The file is incomplete: {name} is missing.") from error
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise RecitaraError(f"{name} cannot be unpacked (damaged or encrypted).") from error


def local(node: etree._Element, name: str) -> list[etree._Element]:
    """All descendants called ``name``, whatever their namespace."""
    return [n for n in node.iter(tag=etree.Element) if etree.QName(n).localname == name]


def joined(node: etree._Element) -> str:
    """All the text inside ``node``, with white space collapsed."""
    return " ".join("".join(str(t) for t in node.itertext()).split())


def xml(data: bytes, name: str) -> etree._Element:
    """Parse XML with entity expansion and network access switched off."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)
    root = etree.fromstring(data, parser)
    if root is None:
        raise RecitaraError(f"{name} is not readable XML.")
    return root
