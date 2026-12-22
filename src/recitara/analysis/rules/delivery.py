"""How a line is spoken, as far as the author says so in the words next to it."""

import re

from recitara.analysis.evidence import cite
from recitara.analysis.lexicon import MANNER, SPEECH_VERB, manner_hint, verb_hint
from recitara.analysis.passages import BookIndex
from recitara.analysis.rules.speakers import Guess
from recitara.domain.book import Chapter
from recitara.domain.delivery import Delivery, Loudness
from recitara.domain.evidence import Basis

_WORDS_TO_MANNER = 14
"""How far behind the verb an adverb may stand and still describe the voice."""


def delivery_of(chapter: Chapter, speech: str, guess: Guess, index: BookIndex) -> Delivery:
    """Read the delivery from the tag ("whispered the boy, trembling") and the punctuation."""
    documented = _from_tag(chapter, guess, index)
    if documented is not None:
        return documented
    words = [w for w in re.findall(r"[^\W\d_]{2,}", speech) if w != "I"]
    if words and all(word.isupper() for word in words):
        return Delivery(intensity=0.9, loudness=Loudness.SHOUT, basis=Basis.INFERRED)
    if re.search(r"![^\w]*$", speech):
        return Delivery(intensity=0.65, basis=Basis.INFERRED)
    return Delivery()


def _from_tag(chapter: Chapter, guess: Guess, index: BookIndex) -> Delivery | None:
    if guess.tag is None:
        return None
    start = guess.tag_offset + guess.tag.start
    text = chapter.text[start : guess.tag_offset + guess.tag.end]
    verb = next(
        (m for m in SPEECH_VERB.finditer(text) if m.group().lower() == guess.tag.verb.lower()), None
    )
    if verb is None:
        return None
    delivery = verb_hint(verb.group()).apply(Delivery())
    first, last = (verb.start(), verb.end()) if delivery != Delivery() else (None, 0)
    for manner in MANNER.finditer(text):
        between = text[min(manner.end(), verb.end()) : max(manner.start(), verb.start())]
        if len(between.split()) > _WORDS_TO_MANNER:
            continue
        delivery = manner_hint(manner.group()).apply(delivery)
        first = min(verb.start(), manner.start()) if first is None else min(first, manner.start())
        last = max(last, manner.end(), verb.end())
    if first is None:
        return None
    evidence = cite(index.at(chapter, start + first), start + first, start + last)
    return delivery.model_copy(update={"basis": Basis.DOCUMENTED, "evidence": (evidence,)})
