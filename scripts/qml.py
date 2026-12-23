"""Checks and formats the QML of the window.

    uv run python scripts/qml.py          # check everything; what CI does
    uv run python scripts/qml.py --fix    # format the files, and list new ones in qmldir

The check knows the types that Python gives to QML (``Recitara.Bridge``): it reads them out of
``desktop/bridge`` first, so a property that does not exist is found here and not by a user.
"""

import json
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
DESKTOP = ROOT / "src/recitara/desktop"
QML = DESKTOP / "qml"
UI = QML / "Recitara/Ui"
TESTS = ROOT / "tests/desktop/qml"
FOLDERS = ("controls", "parts", "shell", "pages")


def tool(name: str) -> str:
    """Return the path of a program that comes with Qt for Python."""
    # Looked up, because on Windows it has an ending.
    found = shutil.which(f"pyside6-{name}", path=sysconfig.get_path("scripts"))
    if found is None:
        raise SystemExit("Qt for Python is not installed. Run: uv sync")
    return found


def run(*command: str) -> subprocess.CompletedProcess[str]:
    """Run a program and collect what it says."""
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)


def main() -> int:
    """Run the script and return its exit code."""
    fix = "--fix" in sys.argv[1:]
    files, tests = sorted(UI.rglob("*.qml")), sorted(TESTS.glob("*.qml"))
    problems = [
        *check_listing(fix=fix),
        *check_format([*files, *tests], fix=fix),
        *lint(files),
        # Tests make things of any type by one function, whose type says little.
        *lint(tests, "--missing-property", "disable"),
    ]
    print("\n".join(problems) or f"{len(files) + len(tests)} QML files are fine.")
    return 1 if problems else 0


def check_listing(*, fix: bool) -> list[str]:
    """Compare ``qmldir`` with the files that are there."""
    lines = ["module Recitara.Ui", "singleton Theme 1.0 Theme.qml", "singleton Icons 1.0 Icons.qml"]
    for folder in FOLDERS:
        # Parts of a page have a folder of their own below it.
        found = sorted((UI / folder).rglob("*.qml"), key=lambda file: file.stem)
        lines += [f"{file.stem} 1.0 {file.relative_to(UI).as_posix()}" for file in found]
    listing, wanted = UI / "qmldir", "\n".join(lines) + "\n"
    if listing.exists() and listing.read_text("utf-8") == wanted:
        return []
    if fix:
        listing.write_text(wanted, "utf-8", newline="\n")
        return []
    return ["qmldir does not list the files that are there. Run: scripts/qml.py --fix"]


def check_format(files: list[Path], *, fix: bool) -> list[str]:
    """Compare every file with what ``qmlformat`` makes of it."""
    wrong = []
    for file in files:
        if file.name == "Icons.qml":  # Made by a script, one icon to a line.
            continue
        # Line ends as in git. Left to itself on Windows, it doubles half of them on their way here.
        answer = run(tool("qmlformat"), "--newline", "unix", str(file))
        if answer.returncode:
            wrong.append(f"{file.relative_to(ROOT)}: {answer.stderr.strip()}")
        elif answer.stdout != file.read_text("utf-8"):
            if fix:
                file.write_text(answer.stdout, "utf-8", newline="\n")
            else:
                wrong.append(f"{file.relative_to(ROOT)}: not formatted. Run: scripts/qml.py --fix")
    return wrong


def lint(files: list[Path], *options: str) -> list[str]:
    """Run ``qmllint`` with the types from Python."""
    with tempfile.TemporaryDirectory() as folder:
        describe_bridge(Path(folder))
        answer = run(
            *(tool("qmllint"), "--max-warnings", "0", "--compiler", "disable", *options),
            *("-I", folder, "-I", str(QML)),
            *(str(file) for file in files),
        )
    said = (answer.stdout + answer.stderr).replace(str(ROOT) + "/", "")
    # The last line repeats the command with the name of every file.
    lines = [line for line in said.splitlines() if line and "pyside6-qmllint" not in line]
    lines = [line for line in lines if not re.match(r"'.*qmllint .* returned \d+", line)]
    return ["\n".join(lines) or "qmllint failed"] if answer.returncode else []


def describe_bridge(target: Path) -> None:
    """Write the types of ``Recitara.Bridge`` in the form that the tools of QML understand."""
    module = target / "Recitara/Bridge"
    module.mkdir(parents=True)
    described = target / "types.json"
    bridges = sorted((DESKTOP / "bridge").glob("*.py"), key=lambda f: (f.name != "base.py", f.name))
    # The base class first: only what comes after it is known to be derived from it.
    sources = [str(file) for file in (*bridges, DESKTOP / "gallery.py")]
    dumped = run(tool("metaobjectdump"), "--quiet", *sources)
    if dumped.returncode:
        raise SystemExit(f"the bridge could not be read: {dumped.stderr}")
    # The tools do not look inside these two; to them they are any value.
    text = re.sub(r'"QVariant(?:Map|List)"', '"QVariant"', dumped.stdout)
    text = text.replace('"type": "float"', '"type": "double"')  # What Python calls a float.
    types = [part for part in json.loads(text) if part["classes"]]
    described.write_text(json.dumps(types), "utf-8")
    made = run(
        tool("qmltyperegistrar"),
        *("--generate-qmltypes", str(module / "bridge.qmltypes")),
        *("--import-name", "Recitara.Bridge", "--major-version", "1"),
        *("-o", str(target / "unused.cpp"), str(described)),
    )
    if made.returncode:
        raise SystemExit(f"the types of the bridge could not be written: {made.stderr}")
    (module / "qmldir").write_text("module Recitara.Bridge\ntypeinfo bridge.qmltypes\n", "utf-8")


if __name__ == "__main__":
    sys.exit(main())
