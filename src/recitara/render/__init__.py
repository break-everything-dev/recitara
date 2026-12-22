"""Performs a chapter: utterances, pauses, timeline, mix, master."""

from recitara.render.chapter import render_chapter, render_segment
from recitara.render.recording import RenderError
from recitara.render.result import RenderedChapter, SoundCredit, TimelineEntry

__all__ = [
    "RenderError",
    "RenderedChapter",
    "SoundCredit",
    "TimelineEntry",
    "render_chapter",
    "render_segment",
]
