"""The type of the ``design`` fixture."""

from collections.abc import Callable

from recitara.domain.voice import VoiceDesign

Designer = Callable[..., VoiceDesign]
