#!/usr/bin/env python3
"""Checks and completes the sound catalogue.

Write an entry with ``id``, ``title``, ``kind``, ``tags`` and ``source`` into
``src/recitara/soundscape/data/catalogue.json`` and run this script. It looks up the
licence and the author where the file is published, refuses anything that is not CC0 or in
the public domain, computes the checksum and fills in the rest.

``source`` is one of

* ``https://commons.wikimedia.org/wiki/File:…``: asked through the Commons API;
* ``https://freesound.org/s/<number>/``: only sounds in FSD50K, a research dataset by
  Freesound's own team that records the licence of every clip and may be downloaded freely.
  (Freesound itself needs an account for downloads.)

``--check`` changes nothing and fails if an entry no longer matches its source.
"""

import argparse
import json
import re
import sys
import tempfile
import time
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from hashlib import sha1, sha256
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx

from recitara.fetch import DownloadError, fetch
from recitara.internet import PROJECT
from recitara.soundscape.catalogue import Recording

CATALOGUE = Path(__file__).parents[1] / "src/recitara/soundscape/data/catalogue.json"
DOWNLOADS = Path(tempfile.gettempdir()) / "recitara-sound-catalogue"

COMMONS_PAGE = "https://commons.wikimedia.org/wiki/"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
COMMONS_LICENCES = {"CC0": "CC0-1.0", "Public domain": "Public domain"}

FREESOUND_PAGE = re.compile(r"https://freesound\.org/s/(\d+)/")
CC0_DEED = "creativecommons.org/publicdomain/zero/1.0/"
# A fixed revision: neither files nor licences can change under our feet.
FSD50K = "datasets/Fhrozen/FSD50k"
FSD50K_REVISION = "ccf1acaff12f3f4a4c10052dddafbb6d22152c9b"
FSD50K_FILES = f"https://huggingface.co/{FSD50K}/resolve/{FSD50K_REVISION}"
FSD50K_CHECKSUMS = f"https://huggingface.co/api/{FSD50K}/paths-info/{FSD50K_REVISION}"

ORDER = tuple(Recording.model_fields)


class CatalogueError(Exception):
    """An entry cannot be accepted. The message says which and why."""


@dataclass(frozen=True)
class Origin:
    """What the publisher says about a file."""

    url: str
    licence: str
    author: str
    bytes: int
    sha256: str | None = None
    sha1: str | None = None


def main() -> int:
    """Run the script and return its exit code."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else "")
    parser.add_argument("--check", action="store_true", help="change nothing, only compare")
    parser.add_argument(
        "--contact",
        default="",
        help="how Wikimedia can reach you; with it their API allows more requests per minute",
    )
    options = parser.parse_args()
    entries: list[dict[str, Any]] = json.loads(CATALOGUE.read_text("utf-8"))
    agent = f"RecitaraSoundCatalogue/1.0 ({options.contact or PROJECT})"
    with httpx.Client(headers={"User-Agent": agent}, timeout=60, follow_redirects=True) as client:
        try:
            origins = {**commons_origins(client, entries), **fsd50k_origins(client, entries)}
            finished = [completed(entry, origins) for entry in entries]
        except (CatalogueError, DownloadError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
    duplicates = len(finished) - len({entry["id"] for entry in finished})
    if duplicates:
        print(f"error: {duplicates} ids are used more than once", file=sys.stderr)
        return 1
    finished.sort(key=lambda entry: str(entry["id"]))
    if options.check:
        outdated = [new["id"] for new in finished if new not in entries]
        print("\n".join(f"out of date: {id}" for id in outdated) or "The catalogue is correct.")
        return 1 if outdated else 0
    CATALOGUE.write_text(json.dumps(finished, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(f"{len(finished)} recordings, all free to use.")
    return 0


def completed(entry: Mapping[str, Any], origins: Mapping[str, Origin]) -> dict[str, Any]:
    """Return the entry with everything its source tells us filled in, and validated."""
    origin = origins.get(entry["source"])
    if origin is None:
        raise CatalogueError(f"{entry['id']}: nothing is known about {entry['source']}")
    unchanged = entry.get("url") == origin.url and "sha256" in entry
    checksum = origin.sha256 or (entry["sha256"] if unchanged else downloaded_checksum(origin))
    facts = {
        "url": origin.url,
        "licence": origin.licence,
        "author": origin.author,
        "bytes": origin.bytes,
    }
    recording = Recording.model_validate({**entry, **facts, "sha256": checksum})
    values = recording.model_dump(mode="json", exclude_defaults=True)
    return {name: values[name] for name in ORDER if name in values}


def downloaded_checksum(origin: Origin) -> str:
    """Download a file, once, and return its SHA-256."""
    path = fetch(origin.url, DOWNLOADS / Path(unquote(origin.url)).name)
    content = path.read_bytes()
    if origin.sha1 is not None and sha1(content).hexdigest() != origin.sha1:
        path.unlink()
        raise CatalogueError(f"{path.name} is not the file its page describes. Run this again.")
    return sha256(content).hexdigest()


def commons_origins(
    client: httpx.Client, entries: Iterable[Mapping[str, Any]]
) -> dict[str, Origin]:
    """Ask Wikimedia Commons about every file of ours that it hosts."""
    pages = sorted({e["source"] for e in entries if e["source"].startswith(COMMONS_PAGE)})
    titles = {unquote(page.removeprefix(COMMONS_PAGE)).replace("_", " "): page for page in pages}
    found = {}
    for batch in batches(sorted(titles), 50):
        query = {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "maxlag": 5,
            "titles": "|".join(batch),
            "prop": "imageinfo",
            "iiprop": "url|sha1|size|extmetadata",
            "iiextmetadatafilter": "LicenseShortName|Artist|Restrictions",
        }
        for page in patient_request(client, "GET", COMMONS_API, params=query)["query"]["pages"]:
            if "imageinfo" not in page:
                raise CatalogueError(f"Commons has no {page['title']}")
            found[titles[page["title"]]] = commons_origin(page["title"], page["imageinfo"][0])
    return found


def commons_origin(title: str, info: Mapping[str, Any]) -> Origin:
    """Judge one file by the licence data Commons keeps for it."""
    facts = {
        name: " ".join(unescape(re.sub(r"<[^>]+>", " ", str(field["value"]))).split())
        for name, field in info["extmetadata"].items()
    }
    licence = COMMONS_LICENCES.get(facts.get("LicenseShortName", ""))
    if licence is None or facts.get("Restrictions"):
        stated = facts.get("Restrictions") or facts.get("LicenseShortName") or "no licence"
        raise CatalogueError(f"{title} is not free for every use: {stated}")
    return Origin(
        url=info["url"].split("?")[0],
        licence=licence,
        author=facts.get("Artist") or "unknown",
        bytes=info["size"],
        sha1=info["sha1"],
    )


def patient_request(client: httpx.Client, method: str, url: str, **content: Any) -> Any:
    """Send a request, waiting for as long as the host tells us to when it is busy."""
    for _ in range(30):
        response = client.request(method, url, **content)
        busy = response.status_code in (429, 503)
        if not busy:
            response.raise_for_status()
            answer = response.json()
            if "error" not in answer:
                return answer
        pause = max(int(response.headers.get("retry-after", 20)), 5)
        print(f"{response.url.host} is busy; waiting {pause} s", file=sys.stderr)
        time.sleep(pause)
    raise CatalogueError(f"{httpx.URL(url).host} did not answer. Try again later.")


def fsd50k_origins(client: httpx.Client, entries: Iterable[Mapping[str, Any]]) -> dict[str, Origin]:
    """Look up every sound of ours that comes from Freesound in the FSD50K dataset."""
    pages = {e["source"]: m[1] for e in entries if (m := FREESOUND_PAGE.fullmatch(e["source"]))}
    if not pages:
        return {}
    clips = {}
    for part in ("dev", "eval"):
        name = f"{part}_clips_info_FSD50K.json"
        listing = fetch(f"{FSD50K_FILES}/metadata/{name}", DOWNLOADS / name)
        for number, clip in json.loads(listing.read_bytes()).items():
            clips[number] = {**clip, "path": f"clips/{part}/{number}.wav"}
    for page, number in pages.items():
        if number not in clips:
            raise CatalogueError(f"{page} is not part of FSD50K")
        if CC0_DEED not in clips[number]["license"]:
            raise CatalogueError(f"{page} is not CC0: {clips[number]['license']}")
    paths = [clips[number]["path"] for number in pages.values()]
    files = patient_request(
        client, "POST", FSD50K_CHECKSUMS, json={"paths": paths, "expand": False}
    )
    known = {file["path"]: file for file in files}
    return {
        page: Origin(
            url=f"{FSD50K_FILES}/{clips[number]['path']}",
            licence="CC0-1.0",
            author=clips[number]["uploader"],
            bytes=known[clips[number]["path"]]["size"],
            sha256=known[clips[number]["path"]]["lfs"]["oid"],
        )
        for page, number in pages.items()
    }


def batches(items: list[str], size: int) -> Iterator[list[str]]:
    """Cut a list into pieces of at most ``size``."""
    return (items[start : start + size] for start in range(0, len(items), size))


if __name__ == "__main__":
    sys.exit(main())
