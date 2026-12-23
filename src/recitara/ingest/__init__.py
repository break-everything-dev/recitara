"""Reads book files into the canonical text."""

from recitara.contract.projects import IngestOptions
from recitara.ingest.epub import extract_cover
from recitara.ingest.loader import load_book

__all__ = ["IngestOptions", "extract_cover", "load_book"]
