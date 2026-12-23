"""Colour arithmetic: mixing as the eye sees it, and contrast as WCAG measures it."""

import math
from collections.abc import Iterable
from typing import NamedTuple


class Colour(NamedTuple):
    """An sRGB colour. Channels go from 0 to 1."""

    red: float
    green: float
    blue: float
    alpha: float = 1.0

    @property
    def hex(self) -> str:
        """The colour as Qt and CSS write it. With alpha, Qt wants that first: ``#aarrggbb``."""
        channels = (self.red, self.green, self.blue)
        digits = "".join(f"{round(c * 255):02x}" for c in channels)
        return f"#{digits}" if self.alpha >= 1 else f"#{round(self.alpha * 255):02x}{digits}"

    def faded(self, alpha: float) -> "Colour":
        """Return the colour, this much of it."""
        return self._replace(alpha=alpha)

    def over(self, ground: "Colour") -> "Colour":
        """Return what is seen where this colour lies on an opaque one."""
        a = self.alpha
        red, green, blue = (
            top * a + below * (1 - a) for top, below in zip(self[:3], ground[:3], strict=True)
        )
        return exact(Colour(red, green, blue))


BLACK = Colour(0, 0, 0)
WHITE = Colour(1, 1, 1)


def colour(text: str) -> Colour:
    """Read ``#rrggbb``."""
    digits = text.removeprefix("#")
    return Colour(*(int(digits[at : at + 2], 16) / 255 for at in (0, 2, 4)))


def exact(value: Colour) -> Colour:
    """Round to the 256 steps a screen has, so that what is checked is what is shown."""
    red, green, blue = (round(min(1.0, max(0.0, c)) * 255) / 255 for c in value[:3])
    return Colour(red, green, blue, value.alpha)


def _linear(channel: float) -> float:
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def _encoded(light: float) -> float:
    return light * 12.92 if light <= 0.0031308 else 1.055 * light ** (1 / 2.4) - 0.055


def luminance(value: Colour) -> float:
    """Return the relative luminance of an opaque colour."""
    red, green, blue = (_linear(c) for c in value[:3])
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: Colour, other: Colour) -> float:
    """Return the contrast ratio of two opaque colours, from 1 to 21."""
    light, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def is_dark(value: Colour) -> bool:
    """Whether white text reads better on it than black text."""
    return luminance(value) < 0.179


def _to_oklab(value: Colour) -> tuple[float, float, float]:
    r, g, b = (_linear(c) for c in value[:3])
    long = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    middle = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    short = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * long + 0.7936177850 * middle - 0.0040720468 * short,
        1.9779984951 * long - 2.4285922050 * middle + 0.4505937099 * short,
        0.0259040371 * long + 0.7827717662 * middle - 0.8086757660 * short,
    )


def _from_oklab(lightness: float, a: float, b: float) -> Colour:
    long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    middle = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    light = (
        4.0767416621 * long - 3.3077115913 * middle + 0.2309699292 * short,
        -1.2684380046 * long + 2.6097574011 * middle - 0.3413193965 * short,
        -0.0041960863 * long - 0.7034186147 * middle + 1.7076147010 * short,
    )
    return exact(Colour(*(_encoded(max(0.0, channel)) for channel in light)))


def oklch(lightness: float, chroma: float, hue: float) -> Colour:
    """Return a colour by lightness, strength and place on the colour wheel, as in CSS."""
    angle = math.radians(hue)
    return _from_oklab(lightness, chroma * math.cos(angle), chroma * math.sin(angle))


def mix(one: Colour, other: Colour, share: float) -> Colour:
    """Mix two opaque colours; ``share`` is how much there is of the first."""
    pairs = zip(_to_oklab(one), _to_oklab(other), strict=True)
    return _from_oklab(*(a * share + b * (1 - share) for a, b in pairs))


def _steps(start: Colour, end: Colour, steps: int = 100) -> Iterable[Colour]:
    for step in range(steps + 1):
        yield mix(end, start, step / steps) if step else start


def moved(start: Colour, end: Colour, grounds: Iterable[Colour], minimum: float) -> Colour:
    """Move a colour towards another until it stands out enough from every ground."""
    grounds = tuple(grounds)
    enough = (c for c in _steps(start, end) if all(contrast(c, g) >= minimum for g in grounds))
    return next(enough, end)


def readable(value: Colour, grounds: Iterable[Colour], minimum: float = 4.5) -> Colour:
    """Return the colour, or the nearest one that can be read on every ground.

    It moves towards black on light grounds and towards white on dark ones; the first ground
    decides which it is.
    """
    grounds = tuple(grounds)
    return moved(value, WHITE if is_dark(grounds[0]) else BLACK, grounds, minimum)
