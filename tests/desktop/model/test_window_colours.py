"""Everything that is written can be read, in every theme and with every binding."""

import pytest

from recitara.desktop.model.colour import colour, contrast, mix
from recitara.desktop.model.cover import CLOTHS, NO_BOOK
from recitara.desktop.model.palette import (
    USED_PAIRS,
    DesktopColours,
    palette,
    voice_colours,
)


def desktop(*colours: str) -> DesktopColours:
    return DesktopColours(*(colour(c) for c in colours))


DESKTOPS = {
    # window, its text, base, alternate base, placeholder, highlight, its text
    "light": desktop("#eff0f1", "#232629", "#ffffff", "#f7f7f7", "#707d8a", "#3daee9", "#ffffff"),
    "dark": desktop("#202326", "#fcfcfc", "#141618", "#1d1f22", "#a1a9b1", "#3daee9", "#fcfcfc"),
    "grey": desktop("#efefef", "#000000", "#ffffff", "#f7f7f7", "#808080", "#308cc6", "#ffffff"),
    "cream": desktop("#eee8d5", "#657b83", "#fdf6e3", "#eee8d5", "#93a1a1", "#268bd2", "#fdf6e3"),
    "stark": desktop("#000000", "#ffffff", "#000000", "#000000", "#ffffff", "#ffff00", "#000000"),
    "faint": desktop("#fafafa", "#bbbbbb", "#ffffff", "#ffffff", "#eeeeee", "#f0f0a0", "#ffffff"),
    # A light page on a dark desk: somebody mixed two themes.
    "mixed": desktop("#2b2b2b", "#dddddd", "#ffffff", "#eeeeee", "#888888", "#aa3355", "#ffffff"),
}
THEMES = [
    *(pytest.param("light", cloth, None, id=f"light {cloth.name}") for cloth in CLOTHS),
    *(pytest.param("dark", cloth, None, id=f"dark {cloth.name}") for cloth in CLOTHS),
    *(pytest.param("desktop", NO_BOOK, given, id=name) for name, given in DESKTOPS.items()),
]


def test_black_on_white_has_the_contrast_the_standard_says():
    assert contrast(colour("#000000"), colour("#ffffff")) == pytest.approx(21)


def test_colours_come_out_as_in_a_browser():
    # Read from pictures of the web app that this design comes from: a mix in Oklab, and two
    # pens given in OkLCh.
    assert mix(colour("#39405a"), colour("#dfe4ea"), 0.09).hex == "#cfd4dc"
    pens = voice_colours(palette("light"))
    assert (pens[28]["tint"].hex, pens[250]["tint"].hex) == ("#ffdcd6", "#cfebff")


@pytest.mark.parametrize(("name", "cloth", "given"), THEMES)
def test_every_pair_that_is_used_can_be_read(name, cloth, given):
    colours = palette(name, cloth, given)
    faint = {
        f"{words} on {ground}": round(contrast(colours[words], colours[ground]), 2)
        for words, ground, minimum in USED_PAIRS
        if contrast(colours[words], colours[ground]) < minimum
    }
    assert not faint


@pytest.mark.parametrize(("name", "cloth", "given"), THEMES)
def test_every_voice_can_be_read_and_seen(name, cloth, given):
    colours = palette(name, cloth, given)
    for hue, pen in voice_colours(colours).items():
        assert contrast(colours["ink"], pen["tint"]) >= 4.5, hue
        assert contrast(pen["ink"], colours["page"]) >= 4.5, hue
        assert contrast(pen["edge"], colours["page"]) >= 3, hue


def test_the_desktops_own_colours_stay_where_they_can_be_read():
    given = DESKTOPS["light"]
    colours = palette("desktop", desktop=given)
    assert (colours["desk"], colours["page"], colours["ink"]) == (
        given.window,
        given.base,
        given.window_text,
    )
