"""How much of the direction a production follows."""

from recitara.domain.delivery import Delivery, Emotion, Loudness
from recitara.domain.evidence import Basis
from recitara.domain.script import Segment
from recitara.domain.settings import ProductionSettings, ReadingStyle

_MODEST = {Loudness.WHISPER: Loudness.SOFT, Loudness.SHOUT: Loudness.LOUD}
_PLAIN_PACE = (0.92, 1.08)


def directed(segment: Segment, settings: ProductionSettings) -> Delivery:
    """Return how a segment is spoken in this production, without the paperwork."""
    delivery = segment.delivery.model_copy(update={"basis": Basis.DEFAULT, "evidence": ()})
    if settings.reading_style is ReadingStyle.DRAMATIC:
        return delivery
    slowest, fastest = _PLAIN_PACE
    return delivery.model_copy(
        update={
            "emotion": Emotion.NEUTRAL,
            "intensity": 0.5,
            "vocalisations": (),
            "note": "",
            "loudness": _MODEST.get(delivery.loudness, delivery.loudness),
            "pace": min(max(delivery.pace, slowest), fastest),
        }
    )
