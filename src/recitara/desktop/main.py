"""Starts the window."""

import argparse
import logging
import sys
from collections.abc import Sequence
from importlib.util import find_spec
from logging.handlers import RotatingFileHandler

from recitara import __version__
from recitara.extras import install_command
from recitara.paths import home_dir, logs_dir

PAGES = ("library", "new", "settings")


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the window until somebody quits it, and return an exit code."""
    options = _options(arguments)
    if find_spec("PySide6") is None:
        print(
            f"The window needs Qt. Install it with: {install_command('desktop')}", file=sys.stderr
        )
        return 1
    _write_log()
    from recitara.desktop.app import RecitaraWindow, make_application
    from recitara.desktop.engine import log_qt_messages
    from recitara.desktop.preferences import PreferenceStore
    from recitara.desktop.session import Session
    from recitara.desktop.single import Doorbell, become_the_one

    target = options.book or (f"page:{options.page}" if options.page else "")
    place = become_the_one(home_dir(), target)
    if place is None:
        return 0
    log_qt_messages()
    app = make_application(sys.argv[:1])
    session = Session(app, lambda: window.keeper.leave())
    window = RecitaraWindow(app, PreferenceStore(), session=session)
    doorbell = Doorbell(home_dir())
    doorbell.rung.connect(window.come_forward)
    window.start(target)
    code = app.exec()
    doorbell.close()
    window.close()
    session.close()
    place.release()
    return code


def _options(arguments: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="recitara-window", description="The window of Recitara.")
    parser.add_argument("book", nargs="?", default="", help="id of a book to open")
    parser.add_argument("--page", choices=PAGES, default="", help="what to show first")
    parser.add_argument("--version", action="version", version=__version__)
    return parser.parse_args(arguments)


def _write_log() -> None:
    """Keep a log: a program without a terminal has nowhere else to say what went wrong."""
    folder = logs_dir()
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        folder / "window.log", maxBytes=1_000_000, backupCount=1, encoding="utf-8"
    )
    handlers: list[logging.Handler] = [handler]
    if sys.stderr:  # On Windows a program without a console has none.
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)


if __name__ == "__main__":
    sys.exit(main())
