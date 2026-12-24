"""Runs the real service on a shelf of samples, with fake voices, for trying the window by hand.

uv run python tests/desktop/sample_service.py /tmp/shelf
RECITARA_HOME=/tmp/shelf uv run recitara-window
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("home", type=Path, help="data folder; filled if it is empty")
    parser.add_argument("--pace", type=float, default=0.4, help="seconds a line takes to record")
    parser.add_argument("--empty", action="store_true", help="a shelf without books")
    parser.add_argument("--damaged", action="store_true", help="with a book that cannot be read")
    options = parser.parse_args()
    os.environ["RECITARA_HOME"] = str(options.home.absolute())

    from sample_shelf import build_shelf, sample_tools

    from recitara.project import studio
    from recitara.service import run

    if not options.empty and not (options.home / "projects").exists():
        build_shelf(options.home, damaged=options.damaged, true_sizes=True)
    tools = sample_tools(options.pace)
    run.Studio = lambda: studio.Studio(tools=tools)
    run.serve(idle_s=1e9)


if __name__ == "__main__":
    main()
