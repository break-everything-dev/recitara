"""Builds the fonts and icons of the window from their npm packages.

Development tool; the results are in git. Needs a folder ``node_modules`` with the packages
``@fontsource-variable/besley``, ``…/cabin``, ``…/literata`` and ``lucide-react``:

    npm install @fontsource-variable/{besley,cabin,literata} lucide-react
    uv run --with fonttools --with brotli python scripts/build_window_assets.py node_modules

Qt draws variable fonts differently on every system, so each weight the window uses becomes a
font of its own. The families get names of ours: a copy of Cabin that is installed on the
computer, in another version or with other weights, must not get in the way.
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from fontTools.merge import Merger
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

UI = Path(__file__).parents[1] / "src/recitara/desktop/qml/Recitara/Ui"

# Our family, style, weight class: package, file name pattern, subsets, axes.
# Literata's letters are drawn for a size; ours is that of the script page.
LATIN = ("latin", "latin-ext")
SANS = (*LATIN, "vietnamese")
BOOK = (*SANS, "greek", "greek-ext", "cyrillic", "cyrillic-ext")
FONTS = [
    ("Recitara Title", "Medium", 500, "besley", "wght-normal", LATIN, {"wght": 500}),
    ("Recitara Title", "SemiBold", 600, "besley", "wght-normal", LATIN, {"wght": 650}),
    ("Recitara Title", "Bold", 700, "besley", "wght-normal", LATIN, {"wght": 750}),
    ("Recitara Title", "Black", 900, "besley", "wght-normal", LATIN, {"wght": 900}),
    ("Recitara Sans", "Regular", 400, "cabin", "wght-normal", SANS, {"wght": 400}),
    ("Recitara Sans", "SemiBold", 600, "cabin", "wght-normal", SANS, {"wght": 600}),
    ("Recitara Sans", "Bold", 700, "cabin", "wght-normal", SANS, {"wght": 700}),
    ("Recitara Book", "Regular", 400, "literata", "opsz-normal", BOOK, {"wght": 400, "opsz": 19}),
    ("Recitara Book", "Italic", 400, "literata", "opsz-italic", BOOK, {"wght": 400, "opsz": 19}),
]  # fmt: skip

ICONS = """
arrow-left arrow-right audio-waveform bell book-open book-plus check chevron-down chevron-left
chevron-right chevron-up circle-check circle-dashed circle-exclamation-point circle-question-mark
clock cloud copy cpu download eighth-notes ellipsis equal-approximately external-link eye eye-off
file-text files folder-open git-merge globe grip-vertical headphones image info key-round keyboard
library-big list loader-circle lock lock-open mic mic-vocal minus monitor moon mouse-pointer-click
palette pause pencil pencil-line play plus power refresh-cw rotate-ccw rotate-cw save scissors
search settings skip-back skip-forward square sun trash trees triangle-exclamation-point undo-2
unplug upload user users volume-2 volume-x x
"""


def main() -> int:
    """Run the script and return its exit code."""
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    packages = Path(sys.argv[1])
    for family, style, weight, package, kind, subsets, axes in FONTS:
        source = packages / "@fontsource-variable" / package
        files = [source / "files" / f"{package}-{subset}-{kind}.woff2" for subset in subsets]
        target = UI / "fonts" / f"{family.replace(' ', '')}-{style}.ttf"
        build_font([f for f in files if f.exists()], axes, family, style, weight, target)
        print(f"{target.name}: {target.stat().st_size // 1024} kB")
        licence = (source / "LICENSE").read_text("utf-8")
        (UI / "fonts" / f"LICENSE-{package.title()}-OFL.txt").write_text(licence, "utf-8")
    write_icons(packages / "lucide-react")
    return 0


def build_font(
    files: list[Path], axes: dict[str, float], family: str, style: str, weight: int, target: Path
) -> None:
    """Freeze every subset at the given place of its axes and join them into one file."""
    with tempfile.TemporaryDirectory() as folder:
        parts = []
        for number, file in enumerate(files):
            font = TTFont(file)
            known = {axis.axisTag for axis in font["fvar"].axes}
            frozen = instantiateVariableFont(font, {k: v for k, v in axes.items() if k in known})
            frozen.flavor = None
            for table in ("STAT", "DSIG", "meta", "HVAR", "MVAR"):
                if table in frozen:
                    del frozen[table]
            parts.append(f"{folder}/{number}.ttf")
            frozen.save(parts[-1])
        joined = Merger().merge(parts) if len(parts) > 1 else TTFont(parts[0])
        rename(joined, family, style, weight)
        joined.save(target)


def rename(font: TTFont, family: str, style: str, weight: int) -> None:
    """Give the font our name; copyright and licence entries stay as they are."""
    full = f"{family} {style}"
    plain = style in {"Regular", "Italic", "Bold"}
    names = font["name"]
    for name_id in (1, 2, 3, 4, 6, 16, 17, 25):
        names.removeNames(nameID=name_id)
    entries = {
        1: family if plain else full,
        2: style if plain else "Regular",
        3: f"{full}; built for Recitara",
        4: full,
        6: full.replace(f" {style}", f"-{style}").replace(" ", ""),
        16: family,
        17: style,
    }
    for name_id, text in entries.items():
        names.setName(text, name_id, 3, 1, 0x409)
    font["OS/2"].usWeightClass = weight
    italic, bold = style == "Italic", style == "Bold"
    regular = not (italic or bold)
    font["OS/2"].fsSelection = (
        (font["OS/2"].fsSelection & ~0b1100001) | italic | bold << 5 | regular << 6
    )
    font["head"].macStyle = bold | italic << 1


def write_icons(package: Path) -> None:
    """Turn the shapes of every icon into the data of one path each."""
    script = """
        const [folder, ...names] = process.argv.slice(1);
        const found = {};
        for (const name of names) {
          const { __iconData } = await import(`${folder}/dist/esm/icons/${name}.mjs`);
          found[name] = __iconData.node;
        }
        console.log(JSON.stringify(found));
    """
    answer = subprocess.run(
        ["node", "--input-type=module", "-e", script, str(package.resolve()), *ICONS.split()],
        check=True,
        capture_output=True,
        text=True,
    )
    lines = [
        f'        "{name}": "{" ".join(path_of(*shape) for shape in shapes)}"'
        for name, shapes in sorted(json.loads(answer.stdout).items())
    ]
    text = ICONS_QML.replace("@ICONS@", ",\n".join(lines))
    (UI / "Icons.qml").write_text(text, "utf-8")
    (UI / "LICENSE-Lucide-ISC.txt").write_text((package / "LICENSE").read_text("utf-8"), "utf-8")
    print(f"{len(lines)} icons")


ICONS_QML = """// SPDX-License-Identifier: ISC
// Made by scripts/build_window_assets.py from the Lucide icons; see LICENSE-Lucide-ISC.txt.
pragma Singleton
import QtQuick

// Strokes on a square of 24 units, to be drawn 2 units wide.
QtObject {
    readonly property var paths: ({
@ICONS@
    })
}
"""


def standing_alone(data: str) -> str:
    """Begin a path with an absolute place, so that it can follow another one."""
    number = r"-?(?:\d*\.\d+|\d+)"
    start = re.match(rf"m({number})[ ,]?({number})(.*)", data, re.DOTALL)
    if start is None:
        return data
    x, y, rest = start.groups()
    # More numbers after a relative move are relative lines; after an absolute one they are not.
    return f"M{x} {y}{'l' if re.match(r'[ ,]?[-.0-9]', rest) else ''}{rest}"


def path_of(shape: str, attributes: dict[str, str]) -> str:
    """Write a simple shape as path data."""
    at = {name: float(v) for name, v in attributes.items() if re.fullmatch(r"-?[\d.]+", v)}
    match shape:
        case "path":
            return standing_alone(attributes["d"])
        case "line":
            return f"M{at['x1']:g} {at['y1']:g}L{at['x2']:g} {at['y2']:g}"
        case "polyline":
            return "M" + "L".join(re.findall(r"[\d.-]+[ ,][\d.-]+", attributes["points"]))
        case "circle" | "ellipse":
            x, y = at["cx"], at["cy"]
            rx, ry = at.get("rx", at.get("r", 0)), at.get("ry", at.get("r", 0))
            half = f"a{rx:g} {ry:g} 0 1 0 "
            return f"M{x - rx:g} {y:g}{half}{2 * rx:g} 0{half}{-2 * rx:g} 0z"
        case "rect":
            x, y, w, h = at.get("x", 0), at.get("y", 0), at["width"], at["height"]
            r = at.get("rx", at.get("ry", 0))
            corner = f"a{r:g} {r:g} 0 0 1 "
            return (
                f"M{x + r:g} {y:g}h{w - 2 * r:g}{corner}{r:g} {r:g}v{h - 2 * r:g}"
                f"{corner}{-r:g} {r:g}h{2 * r - w:g}{corner}{-r:g} {-r:g}v{2 * r - h:g}"
                f"{corner}{r:g} {-r:g}z"
            )
    raise ValueError(f"unknown shape {shape}")


if __name__ == "__main__":
    sys.exit(main())
