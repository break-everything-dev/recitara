"""Takes pictures of the window with the sample shelf, without a screen.

    uv run python scripts/shots.py library
    uv run python scripts/shots.py script --book the-canterville --part 0 --dark --size 960x640
    uv run python scripts/shots.py cast --scale 1.5 --out /tmp/cast.png
    uv run python scripts/shots.py library --state recording
    uv run python scripts/shots.py gallery --theme desktop

PAGE is library, new, settings, gallery, or a part of a book: text, cast, script, make, listen.
Everything runs against the real service, with fake voices. Without a screen Qt draws everything
itself; to see what a graphics driver makes of it, run this with a display and ``--driver``, for
instance under ``xvfb-run``.
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tests" / "desktop"))

BOOK_PAGES = ("text", "cast", "script", "make", "listen")
PAGES = ("library", "new", "settings", "gallery", *BOOK_PAGES)
STATES = ("shelf", "empty", "new", "damaged", "recording", "reading", "lost")


def options_from(arguments: list[str] | None = None) -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("page", choices=PAGES)
    parser.add_argument("--book", default="the-canterville-ghost", help="the beginning of its id")
    parser.add_argument(
        "--part", default="", help="index of a chapter, id of a character, group of the settings"
    )
    parser.add_argument("--detail", default="", help="something on the page, e.g. a line by its id")
    parser.add_argument("--dark", action="store_true", help="the same as --theme dark")
    parser.add_argument("--theme", choices=("light", "dark", "desktop"), default="light")
    parser.add_argument("--size", default="1440x900", help="in logical pixels")
    parser.add_argument("--scale", type=float, default=1.0, help="e.g. 1.25, 1.5 or 2")
    parser.add_argument("--state", choices=STATES, default="shelf")
    parser.add_argument("--scroll", type=float, default=0, help="pixels to scroll down first")
    parser.add_argument("--wait", type=float, default=0.6, help="seconds to let things settle")
    parser.add_argument("--driver", action="store_true", help="draw with the graphics driver")
    parser.add_argument("--out", type=Path, help="default: PAGE.png in the temporary folder")
    return parser.parse_args(arguments)


def prepare(options: argparse.Namespace) -> None:
    """Tell Qt how to draw. This has to happen before it is loaded."""
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if options.driver else "offscreen")
    os.environ["QT_SCALE_FACTOR"] = str(options.scale)
    os.environ["QT_FONT_DPI"] = "96"
    os.environ["QT_QUICK_BACKEND"] = "rhi" if options.driver else "software"


def main() -> int:
    """Run the script and return its exit code."""
    options = options_from()
    prepare(options)
    from sampled import SampledWindow

    width, _, height = options.size.partition("x")
    target = options.out or Path(tempfile.gettempdir()) / f"{options.page}.png"
    theme = "dark" if options.dark else options.theme
    with tempfile.TemporaryDirectory() as folder:
        os.environ["RECITARA_HOME"] = folder
        sample = SampledWindow(Path(folder), state=options.state, theme=theme, motion="reduced")
        try:
            sample.window.resize(int(width), int(height))
            sample.show(options.page, options.book, options.part, options.detail)
            sample.settle(options.wait)
            if options.scroll:
                sample.scroll(options.scroll)
                sample.settle(0.2)
            sample.picture(target)
        finally:
            sample.close()
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
