"""Reads book files into the canonical text."""

from recitara.ingest.epub import extract_cover
from recitara.ingest.loader import load_book
from recitara.ingest.options import IngestOptions

__all__ = ["IngestOptions", "extract_cover", "load_book"]
