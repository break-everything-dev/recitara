"""Finds a sound for plain words: the user's own, a recording, or a synthetic one."""

import hashlib
import logging
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import AudioClip, Samples
from recitara.ports import SoundAsset
from recitara.soundscape.looping import excerpt, layered, recurring
from recitara.soundscape.matching import (
    THRESHOLD,
    Match,
    concepts,
    is_sound,
    match,
    total_weight,
)
from recitara.soundscape.prepare import finish_bed, finish_event
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.sound import Sound, SoundUnavailableError
from recitara.soundscape.strokes import USUAL, strokes_in, struck

_LOG = logging.getLogger(__name__)

_DERIVED = 0.12  # a bed made of events, or an event cut from a bed, is second best
_SAME = 0.02  # differences in score too small to mean anything
_MOMENT_S = 7.0


@dataclass(frozen=True, slots=True)
class _Offer:
    sound: Sound
    match: Match
    score: float


class MatchingLibrary:
    """Implements the ``SoundLibrary`` port over a fixed list of sounds."""

    def __init__(self, sounds: Sequence[Sound], shelf: Shelf) -> None:
        self.sounds = tuple(sounds)
        self._shelf = shelf

    def find(self, description: str, *, loop: bool, seed: int = 0) -> SoundAsset | None:
        """Return the best match, or ``None`` if nothing would fit."""
        unavailable: set[str] = set()
        count = strokes_in(description)
        while parts := self.choose(description, loop=loop, seed=seed, without=unavailable):
            layers: list[Samples] = []
            for sound in parts:
                try:
                    layers.append(self._load(sound, loop=loop, seed=seed, strokes=count))
                except SoundUnavailableError as error:
                    _LOG.info("Looking for another “%s”: %s", description, error)
                    unavailable.add(sound.id)
                    break
            else:
                counted = not loop and count is not None and parts[0].strikes
                return self._asset(parts, layers, loop=loop, whole=counted)
        _LOG.info("No sound for “%s”", description)
        return None

    def choose(
        self, description: str, *, loop: bool, seed: int = 0, without: Collection[str] = ()
    ) -> tuple[Sound, ...]:
        """Decide what answers a description: nothing, one sound, or two to be layered.

        ``without`` names sounds that must not be used, for example because they could not
        be downloaded.
        """
        wanted = concepts(description)
        count = strokes_in(description)
        miscounting = {s.id for s in self.sounds if not loop and not _can_strike(s, count)}
        without = miscounting.union(without)
        for offer in self._ranked(wanted, loop=loop, seed=seed, without=without):
            missing = wanted - offer.match.covered
            extra = self._second_layer(missing, seed=seed, without=without) if loop else None
            covered = offer.match.covered | (extra.match.covered if extra else frozenset())
            if total_weight(covered) >= THRESHOLD * total_weight(wanted):
                return (offer.sound, extra.sound) if extra else (offer.sound,)
        return ()

    def _ranked(
        self, wanted: frozenset[str], *, loop: bool, seed: int, without: Collection[str]
    ) -> list[_Offer]:
        """Everything that shares something with the description, best first.

        Equally good sounds are ordered by the seed, so that two books do not always get the
        same rain, and one book always does.
        """
        offers = [o for o in self._offers(wanted, loop=loop) if o.sound.id not in without]
        order = {offer.sound.id: _draw(sorted(wanted), offer.sound.id, seed) for offer in offers}
        return sorted(offers, key=lambda o: (-round(o.score / _SAME), order[o.sound.id]))

    def _offers(self, wanted: frozenset[str], *, loop: bool) -> Iterator[_Offer]:
        if not wanted:
            return
        for sound in self.sounds:
            found = match(wanted, sound.tags)
            if found is None:
                continue
            derived = sound.loops != loop
            if derived and not (sound.repeats_every_s if loop else sound.has_moments):
                continue
            preference = sound.preference if found.coverage >= THRESHOLD else 0.0
            yield _Offer(sound, found, found.score + preference - (_DERIVED if derived else 0.0))

    def _second_layer(
        self, missing: frozenset[str], *, seed: int, without: Collection[str]
    ) -> _Offer | None:
        """A bed for something audible that is still missing, like the wind in "rain and wind"."""
        if not any(is_sound(concept) for concept in missing):
            return None
        for offer in self._ranked(missing, loop=True, seed=seed, without=without):
            if any(is_sound(concept) for concept in offer.match.covered):
                return offer
        return None

    def _asset(
        self, parts: tuple[Sound, ...], layers: list[Samples], *, loop: bool, whole: bool
    ) -> SoundAsset:
        return SoundAsset(
            id="+".join(part.id for part in parts),
            title=" and ".join(part.title for part in parts),
            clip=AudioClip(samples=self._mixed(parts, layers), sample_rate=RATE),
            loopable=loop,
            licence=_joined(part.licence for part in parts),
            author=_joined(part.author for part in parts),
            source_url=_joined(part.source_url for part in parts),
            server=_joined(part.file.host for part in parts if part.file),
            synthetic=all(part.synthetic for part in parts),
            whole=whole,
        )

    def _mixed(self, parts: tuple[Sound, ...], layers: list[Samples]) -> Samples:
        if len(layers) == 1:
            return layers[0]
        first, second = layers
        return self._shelf.get(
            " ".join(part.id for part in parts),
            (_digest(first), _digest(second)),
            lambda: finish_bed(layered(first, second)),
        )

    def _load(self, sound: Sound, *, loop: bool, seed: int, strokes: int | None) -> Samples:
        samples = sound.load(seed)
        if sound.stroke_every_s is not None:
            count = strokes or USUAL
            samples = finish_event(struck(samples, count, every_s=sound.stroke_every_s, seed=seed))
        if sound.loops == loop:
            return samples
        every_s = sound.repeats_every_s
        if loop and every_s is not None:
            return self._shelf.get(
                f"{sound.id} recurring",
                (sound.id, every_s, seed, _digest(samples)),
                lambda: finish_bed(recurring(samples, every_s=every_s, seed=seed)),
            )
        moment = excerpt(samples, length_s=_MOMENT_S, seed=seed)
        return finish_event(moment)


def _can_strike(sound: Sound, count: int | None) -> bool:
    """Whether a sound has, or can be given, the number of strokes that is asked for."""
    return count is None or not sound.strikes or sound.strokes in (None, count)


def _joined(texts: Iterator[str]) -> str:
    return "; ".join(dict.fromkeys(text for text in texts if text))


def _digest(samples: Samples) -> str:
    return hashlib.sha256(samples.tobytes()).hexdigest()[:16]


def _draw(*key: object) -> bytes:
    return hashlib.sha256(repr(key).encode()).digest()
