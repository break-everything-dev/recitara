"""Takes finished files somewhere else. Runs in a worker: a memory stick can be slow."""

import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

from recitara.ports import RecitaraError


def copy_files(files: Sequence[Path], folder: Path, own: str, tell: Callable[[int], None]) -> Path:
    """Copy files into a folder and return where they are.

    Several files get a folder of their own, called ``own``. ``tell`` hears how many are done.
    A file with the same name is replaced, but only once the new one is there completely.
    """
    target = folder / own if len(files) > 1 else folder
    draft: Path | None = None
    try:
        target.mkdir(parents=True, exist_ok=True)
        if any(target.samefile(file.parent) for file in files):
            raise RecitaraError("The files are in this folder already. Choose another one.")
        for done, file in enumerate(files):
            tell(done)
            draft = target / f".{file.name}.part"
            shutil.copyfile(file, draft)
            draft.replace(target / file.name)
            draft = None
    except OSError as error:
        reason = error.strerror or type(error).__name__
        raise RecitaraError(f"The files could not be copied to {target}: {reason}.") from error
    finally:
        if draft:
            draft.unlink(missing_ok=True)
    return target
