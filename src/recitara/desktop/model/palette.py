"""The colours of the window: a stage manager's prompt book.

Paper lies on a desk that takes on a little of the colour of the book's binding, the *cloth*.
Three signal colours come from the cue lights backstage and mean one thing each: green makes a
sound or sets work going, amber needs you, red went wrong.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from recitara.desktop.model.colour import (
    BLACK,
    WHITE,
    Colour,
    colour,
    contrast,
    is_dark,
    mix,
    moved,
    oklch,
    readable,
)
from recitara.desktop.model.cover import NO_BOOK, Cloth
from recitara.desktop.model.voice_colour import HUES

Palette = Mapping[str, Colour]


@dataclass(frozen=True)
class DesktopColours:
    """What we ask the desktop's own palette for, by the names Qt has for it."""

    window: Colour
    window_text: Colour
    base: Colour
    alternate_base: Colour
    placeholder_text: Colour
    highlight: Colour
    highlighted_text: Colour


def _colours(**values: str) -> dict[str, Colour]:
    return {name: colour(value) for name, value in values.items()}


LIGHT = _colours(
    ink="#1b2136", soft="#4c556e", page="#ffffff", well="#f0f2f6", desk="#dfe4ea",
    edge="#8a93a6", hair="#d3d9e2",
    go="#0b6e4f", goWords="#ffffff", goTint="#dcefe7",
    wait="#8a4b00", waitTint="#fbebcf",
    stop="#a5243d", stopTint="#fbe3e6",
    selection="#cfd8ee",
)  # fmt: skip
DARK = _colours(
    ink="#e8ebf5", soft="#aab3cc", page="#1d2540", well="#161d34", desk="#141a2e",
    edge="#6d789a", hair="#323c5e",
    go="#63c99c", goWords="#0e1424", goTint="#1f4344",
    wait="#f0b45a", waitTint="#443a35",
    stop="#ff9aa5", stopTint="#4a2c42",
    selection="#46568c",
)  # fmt: skip

CLOTH_IN_DESK = 0.09
"""How much of the binding the desk takes on: enough to feel, too little to notice."""

USED_PAIRS: tuple[tuple[str, str, float], ...] = (
    *((text, ground, 4.5) for text in ("ink", "soft") for ground in ("page", "well", "desk")),
    *((signal, ground, 4.5) for signal in ("go", "wait", "stop") for ground in ("page", "well")),
    ("stop", "desk", 4.5), ("wait", "desk", 4.5), ("go", "desk", 3.0),
    *((name, f"{name}Tint", 4.5) for name in ("go", "wait", "stop")),
    *((text, f"{name}Tint", 4.5) for text in ("ink", "soft") for name in ("go", "wait", "stop")),
    ("goWords", "go", 4.5), ("goWords", "goHover", 4.5),
    ("solidWords", "solid", 4.5), ("solidWords", "solidHover", 4.5),
    ("notice", "noticeWords", 4.5),
    ("ink", "selection", 4.5), ("ink", "heard", 4.5), ("ink", "hover", 4.5), ("ink", "chosen", 4.5),
    ("soft", "hover", 4.5), ("soft", "chosen", 4.5),
    ("clothWords", "cloth", 4.5), ("clothSoft", "cloth", 4.5), ("clothSecond", "cloth", 4.5),
    ("clothWords", "clothHover", 4.5), ("clothSoft", "clothHover", 4.5),
    *(("solid", ground, 3.0) for ground in ("page", "well", "desk")),
    *(("focus", ground, 3.0) for ground in ("page", "well", "desk")),
    ("edge", "page", 3.0), ("sound", "well", 3.0), ("sound", "page", 3.0),
)  # fmt: skip
"""Which colour is used on which, and the contrast that needs: 4.5 for words, 3 for shapes."""


def palette(name: str, cloth: Cloth = NO_BOOK, desktop: DesktopColours | None = None) -> Palette:
    """Return every colour of a theme: ``light``, ``dark``, or ``desktop`` with its colours."""
    if name == "desktop" and desktop is not None:
        base = _from_desktop(desktop)
    else:
        base = dict(DARK if name == "dark" else LIGHT)
        base["desk"] = mix(cloth.ground, base["desk"], CLOTH_IN_DESK)
        base |= {"solid": base["ink"], "solidWords": base["page"], "focus": base["ink"]}
    # The colour of the binding where it stands on paper, whichever half shows: it is what marks
    # scenes and background sounds.
    cloth_seen = cloth.second if is_dark(base["page"]) else cloth.ground
    sound = readable(cloth_seen, [base["well"], base["page"], base["desk"]], 3)
    return {**base, **_derived(base), **_binding(cloth), "sound": sound}


def _derived(base: Palette) -> dict[str, Colour]:
    ink, page, go = base["ink"], base["page"], base["go"]
    return {
        "goHover": _hover(go, base["goWords"], ink, 0.88),
        "solidHover": _hover(base["solid"], base["solidWords"], page, 0.85),
        # Rows under the mouse, and the row that is open.
        "hover": mix(ink, page, 0.04),
        "chosen": base["well"],
        # A veil for quiet buttons, which lie on paper, desk and tints alike.
        "veil": ink.faded(0.09),
        "press": ink.faded(0.16),
        "mark": ink.faded(0.45),
        "faint": ink.faded(0.2),
        "heard": _tint(go, page, (ink,), strongest=0.26),
        "notice": ink,
        "noticeWords": page,
        "shade": colour("#0c1123").faded(0.55),
    }


def _hover(ground: Colour, words: Colour, towards: Colour, share: float) -> Colour:
    """Return a ground under the mouse: a little different, and never harder to read."""
    shifted = mix(ground, towards, share)
    return shifted if contrast(words, shifted) >= 4.5 else ground


def _binding(cloth: Cloth) -> dict[str, Colour]:
    soft = WHITE.faded(0.82).over(cloth.ground)
    return {
        "cloth": cloth.ground,
        "clothSecond": readable(cloth.second, [cloth.ground]),
        "clothHover": WHITE.faded(0.12).over(cloth.ground),
        "clothWords": WHITE,
        "clothSoft": soft,
    }


def _from_desktop(given: DesktopColours) -> dict[str, Colour]:
    """Fill our roles from the desktop's palette, and move what could not be read.

    The method is Akroa's: the desktop's surfaces stay as they are, unless they cannot be told
    apart, and whatever is written on them moves towards black or white until it is legible.
    """
    desk = given.window.over(WHITE)
    dark = is_dark(desk)
    page = given.base.over(desk)
    if is_dark(page) != dark or contrast(page, desk) < 1.04:
        page = moved(desk, _side(desk), [desk], 1.04)
    well = given.alternate_base.over(page)
    if is_dark(well) != dark or contrast(well, page) < 1.05:
        well = moved(page, _side(page), [page], 1.08)
    grounds = (page, desk, well)
    ink = readable(given.window_text.over(desk), grounds, 7)
    # Hover, selection and tints take a little contrast away from what is written on them.
    soft = readable(mix(ink, given.placeholder_text.over(page), 0.5), grounds, 5.5)
    highlight = given.highlight.over(page)
    solid = readable(highlight, grounds)
    own = DARK if dark else LIGHT
    signals = {name: readable(own[name], grounds, 5.5) for name in ("go", "wait", "stop")}
    tints = {
        f"{name}Tint": _tint(value, page, (ink, soft, value)) for name, value in signals.items()
    }
    return {
        "ink": ink, "soft": soft, "page": page, "well": well, "desk": desk,
        "edge": moved(mix(ink, page, 0.35), ink, grounds, 3),
        "hair": moved(page, ink, [page, desk], 1.3),
        **signals, **tints,
        "goWords": readable(own["goWords"], [signals["go"]]),
        "selection": _tint(highlight, page, (ink,), strongest=0.4),
        "solid": solid,
        "solidWords": readable(given.highlighted_text.over(solid), [solid]),
        "focus": solid,
    }  # fmt: skip


def _side(value: Colour) -> Colour:
    """Return the direction in which a tone can move without changing from light to dark."""
    dark = is_dark(value)
    near_the_end = contrast(value, BLACK if dark else WHITE) < 1.3
    return WHITE if dark == near_the_end else BLACK


def _tint(value: Colour, page: Colour, words: tuple[Colour, ...], strongest: float = 0.2) -> Colour:
    """Return the strongest tint of a colour on which these words can still be read."""
    for step in range(round(strongest * 100), 0, -1):
        tint = mix(value, page, step / 100)
        if all(contrast(word, tint) >= 4.5 for word in words):
            return tint
    return page


def voice_colours(on: Palette) -> dict[int, dict[str, Colour]]:
    """Return the highlighter pens: for every hue a tint, an ink for names, and an edge.

    Words stay readable on the tint, and names on paper, whatever the paper looks like.
    """
    page, ink = on["page"], on["ink"]
    dark = is_dark(page)
    pens = {}
    for hue in HUES:
        tint = oklch(0.38, 0.07, hue) if dark else oklch(0.93, 0.05, hue)
        name = oklch(0.83, 0.10, hue) if dark else oklch(0.45, 0.12, hue)
        edge = oklch(0.68, 0.11, hue) if dark else oklch(0.62, 0.13, hue)
        pens[hue] = {
            "tint": moved(tint, page, [ink], 4.5),
            "ink": readable(name, (page, on["desk"])),
            "edge": readable(edge, [page], 3),
        }
    return pens
