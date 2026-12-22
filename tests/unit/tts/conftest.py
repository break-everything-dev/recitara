import pytest
from voice_designs import Designer

from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import Gender, Timbre, VoiceDesign


@pytest.fixture
def design() -> Designer:
    """Build a design from plain values, as if a user had filled in the form."""

    def build(
        gender: Gender = Gender.FEMALE,
        age: int = 35,
        pitch: float = 0.0,
        pace: float | None = None,
        energy: float = 0.5,
        accent: str = "",
        timbre: tuple[Timbre, ...] = (),
        description: str = "",
    ) -> VoiceDesign:
        given = Attributed(value=1.0) if pace is None else Attributed(value=pace, basis=Basis.USER)
        return VoiceDesign(
            gender=Attributed(value=gender),
            age=Attributed(value=age),
            pitch=Attributed(value=pitch),
            pace=given,
            energy=Attributed(value=energy),
            accent=Attributed(value=accent),
            timbre=Attributed(value=timbre),
            description=description,
        )

    return build
