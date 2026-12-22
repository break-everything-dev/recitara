"""Feature entry points that need translating before the use cases can use them.

They are looked up when called, so that a missing optional part costs one feature and not
the whole program.
"""

from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from recitara.domain.base import Model
from recitara.llm import LanguageModelConfig
from recitara.ports import RecitaraError


class CatalogueEntry(Model):
    """A book in the Project Gutenberg catalogue."""

    id: int
    title: str
    author: str = ""
    language: str = "en"
    url: str = ""


def search_gutenberg(query: str) -> list[CatalogueEntry]:
    """Search the Project Gutenberg catalogue."""
    found = _entry_point("recitara.ingest.gutenberg", "search")(query)
    return [CatalogueEntry.model_validate(entry.model_dump()) for entry in found]


def download_gutenberg(ebook_id: int, target_dir: Path) -> None:
    """Download a book into ``target_dir``."""
    _entry_point("recitara.ingest.gutenberg", "download")(ebook_id, target_dir)


def extract_cover(source: Path) -> bytes | None:
    """Return the cover image inside a book file, if it has one."""
    image = _entry_point("recitara.ingest", "extract_cover")(source)
    return image if isinstance(image, bytes) else None


def list_models(config: LanguageModelConfig) -> list[str]:
    """Ask a language model service which models it offers. Contacts the service."""
    return list(_entry_point("recitara.llm", "list_models")(config))


def set_speech_keys(engine_id: str, values: dict[str, str]) -> None:
    """Hand a speech service its keys. Without the hook, engines use the environment only."""
    if find_spec("recitara.tts.credentials") is not None:
        _entry_point("recitara.tts.credentials", "set_credentials")(engine_id, values)


def _entry_point(module: str, name: str) -> Any:
    try:
        return getattr(import_module(module), name)
    except (ImportError, AttributeError) as error:
        raise RecitaraError(f"This version of Recitara was built without {module}.") from error
