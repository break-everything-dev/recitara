"""Works out how someone sounds: pitch, pace, energy and timbre."""

from dataclasses import dataclass, field
from typing import NamedTuple

from recitara.casting import clues
from recitara.casting.profile import Profile, Statement, describes_voice
from recitara.casting.traits import inferred
from recitara.domain.evidence import Attributed, Evidence
from recitara.domain.voice import Timbre

_MOST_TIMBRES = 3
_OPPOSITES = (
    {Timbre.BRIGHT, Timbre.DARK},
    {Timbre.SHRILL, Timbre.DARK},
    {Timbre.SHRILL, Timbre.SOFT},
    {Timbre.BOOMING, Timbre.THIN},
    {Timbre.BOOMING, Timbre.SOFT},
    {Timbre.BOOMING, Timbre.BREATHY},
    {Timbre.GRAVELLY, Timbre.SMOOTH},
    {Timbre.CREAKY, Timbre.SMOOTH},
    {Timbre.WARM, Timbre.HOLLOW},
)


class _AgeEffect(NamedTuple):
    up_to: int
    pace: float
    energy: float
    timbre: Timbre | None = None


_AGE_EFFECTS = (
    _AgeEffect(6, 0.02, 0.2, Timbre.THIN),
    _AgeEffect(12, 0.06, 0.2, Timbre.BRIGHT),
    _AgeEffect(19, 0.05, 0.12, Timbre.BRIGHT),
    _AgeEffect(34, 0.02, 0.05),
    _AgeEffect(59, 0.0, 0.0),
    _AgeEffect(69, -0.04, -0.05),
    # A creak is easily overdone, so age alone only brings it on late in life.
    _AgeEffect(79, -0.08, -0.1),
    _AgeEffect(200, -0.13, -0.18, Timbre.CREAKY),
)
_UNREMARKABLE = (Timbre.WARM, Timbre.CRISP, Timbre.SMOOTH, Timbre.BRIGHT, Timbre.DARK)


@dataclass
class _Pull:
    """All clues for one attribute, and what they were."""

    amounts: list[float] = field(default_factory=list)
    because: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)

    def add(self, amount: float, quote: str, evidence: tuple[Evidence, ...] = ()) -> None:
        self.amounts.append(amount)
        if quote not in self.because:
            self.because.append(quote)
            self.evidence += evidence

    @property
    def total(self) -> float:
        """The strongest clue in full, the next by half, and so on.

        'Low', 'mysterious' and 'like an oracle' describe one voice, not three descents.
        """
        strongest_first = sorted(self.amounts, key=abs, reverse=True)
        return sum(amount / place for place, amount in enumerate(strongest_first, 1))

    def explain(self, value: float) -> Attributed[float]:
        if not self.because:
            return inferred(value, 0.3, "Nothing out of the ordinary is mentioned.")
        return inferred(
            value,
            min(0.8, 0.3 + 0.15 * len(self.because)),
            f"Inferred from {', '.join(self.because[:4])}.",
            tuple(self.evidence),
        )


@dataclass(frozen=True)
class Temperament:
    """The part of a design that comes from character rather than from birth."""

    pitch: Attributed[float]
    pace: Attributed[float]
    energy: Attributed[float]
    timbre: Attributed[tuple[Timbre, ...]]


_PLEASANT = "A narrator should be pleasant to hear for hours and not draw attention."
GOOD_READER = Temperament(
    pitch=inferred(-0.1, 0.4, _PLEASANT),
    pace=inferred(0.98, 0.4, _PLEASANT),
    energy=inferred(0.45, 0.4, _PLEASANT),
    timbre=inferred((Timbre.WARM, Timbre.SMOOTH), 0.4, _PLEASANT),
)
"""A narrator about whom the book says nothing."""


def infer_temperament(profile: Profile, age: int, spread: float) -> Temperament:
    """Add up what every clue and the age contribute.

    ``spread``, from -1 to 1, nudges the pitch of people about whom nothing is said, so
    that three nameless servants do not sound like one.
    """
    pitch, pace, energy = _Pull(), _Pull(), _Pull()
    timbres: dict[Timbre, tuple[Statement, str]] = {}
    for clue in clues.TEMPERAMENT:
        for statement, found in profile.search(
            clue.words, identity=clue.identity, names=clue.identity
        ):
            if clue.voice_only and not describes_voice(statement, found):
                continue
            quote = statement.quote(found)
            # What is said about the voice itself weighs more than what character implies.
            weight = 1.3 if statement.about_voice else 1.0
            for pull, amount in ((pitch, clue.pitch), (pace, clue.pace), (energy, clue.energy)):
                if amount:
                    pull.add(weight * amount, quote, statement.evidence)
            for timbre in clue.timbre:
                timbres.setdefault(timbre, (statement, quote))
            break
    of_age = next(effect for effect in _AGE_EFFECTS if age <= effect.up_to)
    years = f"an age of about {age}"
    for pull, amount in ((pace, of_age.pace), (energy, of_age.energy)):
        if amount:
            pull.add(amount, years)
    return Temperament(
        pitch=pitch.explain(_clamp(pitch.total if pitch.because else 0.2 * spread, -1, 1)),
        pace=pace.explain(_clamp(1 + pace.total, 0.7, 1.4)),
        energy=energy.explain(_clamp(0.5 + energy.total, 0.05, 1)),
        timbre=_choose_timbre(timbres, of_age.timbre, years, spread),
    )


def _choose_timbre(
    found: dict[Timbre, tuple[Statement, str]], of_age: Timbre | None, years: str, spread: float
) -> Attributed[tuple[Timbre, ...]]:
    chosen: list[Timbre] = []
    for timbre in (*found, *((of_age,) if of_age else ())):
        clashes = any({timbre, other} in _OPPOSITES for other in chosen)
        if timbre not in chosen and not clashes and len(chosen) < _MOST_TIMBRES:
            chosen.append(timbre)
    if not chosen:
        pick = _UNREMARKABLE[int((spread + 1) / 2 * len(_UNREMARKABLE)) % len(_UNREMARKABLE)]
        return inferred(
            (pick,), 0.2, "Nothing is said about it; picked to tell this voice from the others."
        )
    because = list(dict.fromkeys(found[timbre][1] for timbre in chosen if timbre in found))
    evidence = [e for timbre in chosen if timbre in found for e in found[timbre][0].evidence]
    if of_age in chosen and of_age not in found:
        because.append(years)
    return inferred(
        tuple(chosen),
        min(0.8, 0.35 + 0.15 * len(because)),
        f"Inferred from {', '.join(because)}.",
        tuple(dict.fromkeys(evidence)),
    )


def _clamp(value: float, lowest: float, highest: float) -> float:
    return round(max(lowest, min(highest, float(value))), 2) + 0.0  # Never '-0.0'.
