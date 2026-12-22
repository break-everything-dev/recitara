"""Performs a chapter: utterances, pauses, timeline, mix, master."""

from recitara.render.cache import PIPELINE_VERSION
from recitara.render.chapter import render_chapter, render_segment
from recitara.render.mastering import MIX_VERSION
from recitara.render.recording import RenderError
from recitara.render.result import RenderedChapter, SoundCredit, TimelineEntry

SOUND_VERSION = f"{PIPELINE_VERSION}.{MIX_VERSION}"
"""Changes whenever the same script would sound different than with an earlier Recitara."""

__all__ = [
    "SOUND_VERSION",
    "RenderError",
    "RenderedChapter",
    "SoundCredit",
    "TimelineEntry",
    "render_chapter",
    "render_segment",
]
