"""Turns a script into the list of lines to perform."""

from recitara import speechtext
from recitara.domain.book import Chapter
from recitara.domain.engine import EngineCapabilities
from recitara.domain.script import ChapterScript
from recitara.domain.settings import ProductionSettings, ReadingStyle
from recitara.render.context import plan_contexts
from recitara.render.nuance import plan_nuances
from recitara.render.speaking import Line
from recitara.render.utterances import has_words, plan_utterances
from recitara.speechtext import Lexicon


def plan_lines(
    chapter: Chapter,
    script: ChapterScript,
    settings: ProductionSettings,
    capabilities: EngineCapabilities,
    lexicon: Lexicon | None,
    *,
    with_sounds: bool = False,
) -> list[Line]:
    """Return everything that is spoken in a chapter, in order.

    Utterances that consist of nothing but punctuation are left out. ``with_sounds`` says
    that there is a sound library, so that the moments of its cues matter.
    """

    def spoken(text: str) -> str:
        return speechtext.to_spoken(text, language=settings.language, lexicon=lexicon).strip()

    planned = plan_utterances(
        chapter,
        script,
        settings,
        max_chars=capabilities.max_chars,
        spoken_length=lambda text: len(spoken(text)),
    )
    utterances = [u for u in planned if has_words(chapter.slice(u.start, u.end))]
    plain = settings.reading_style is ReadingStyle.PLAIN
    cues = script.cues if with_sounds and settings.soundscape.enabled and not plain else ()
    return [
        Line(
            utterance,
            nuance,
            context,
            time_words=any(c.at < utterance.end and utterance.start < c.until for c in cues),
        )
        for utterance, nuance, context in zip(
            utterances,
            plan_nuances(chapter, utterances, settings, capabilities),
            plan_contexts(chapter, utterances, spoken),
            strict=True,
        )
    ]
