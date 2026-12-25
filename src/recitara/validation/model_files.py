"""The files of the listening models: which there are, and whether they are on this computer.

Those we have worked with are fetched like the voices: file by file, and checked. The library behind
them fetches the others, at a fixed revision, and any other repository somebody names, unchecked.
``docs/validation.md`` says how to renew the revisions.
"""

import contextlib
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from recitara.contract.downloads import LISTENING, Download
from recitara.fetch import DownloadError, fetch
from recitara.internet import allow, host_of
from recitara.paths import models_dir
from recitara.ports import Progress, RecitaraError

_HUB = "https://huggingface.co"
_WHAT = "the listening model"
WHAT_ELSE = (
    "Name another one, or go without checking: in the window under “More settings”, Checking, or "
    "with: recitara settings BOOK validation.recogniser auto, or validation.enabled off"
)
"""What can be done if a model cannot be had."""
_ABOUT = "It listens to every line and compares it with the page."


class RecogniserError(RecitaraError):
    """The listening model could not be loaded."""


@dataclass(frozen=True, slots=True)
class _Model:
    """A model that others publish, at the revision that was current when we looked."""

    revision: str
    size_mb: float
    files: dict[str, str] = field(default_factory=dict)
    """The digests of its files, for those we fetch ourselves."""


_ENGLISH_WORDS = {
    "tokenizer.json": "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df",
    "vocabulary.txt": "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf",
}
_LARGE = _Model("edaa852ec7e145841d8ffdb056a99866b5f0a478", 3091)
_TURBO = _Model("0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf", 1622)
_MODELS = {
    "base.en": _Model(
        "3d3d5dee26484f91867d81cb899cfcf72b96be6c",
        148,
        {
            "config.json": "f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb",
            **_ENGLISH_WORDS,
            "model.bin": "2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef",
        },
    ),
    "base": _Model(
        "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
        148,
        {
            "config.json": "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
            "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
            "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
            "model.bin": "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
        },
    ),
    "small.en": _Model(
        "d1d751a5f8271d482d14ca55d9e2deeebbae577f",
        486,
        {
            "config.json": "666a9605530ac1f61fa8177f3702b4dacec9966749e42610839fcc32661d5fae",
            **_ENGLISH_WORDS,
            "model.bin": "62b2a45b05ee59acb4a5341b33ee35e041395d378d418a18acfe4c9e768ee37a",
        },
    ),
    "tiny.en": _Model("0d3d19a32d3338f10357c0889762bd8d64bbdeba", 78),
    "tiny": _Model("d90ca5fe260221311c53c58e660288d3deb8d356", 78),
    "small": _Model("536b0662742c02347bc0e980a01041f333bce120", 486),
    "medium.en": _Model("a29b04bd15381511a9af671baec01072039215e3", 1531),
    "medium": _Model("08e178d48790749d25932bbc082711ddcfdfbc4f", 1531),
    "large-v1": _Model("b07c8d4be0be90092aa01a29c975077acb8d15c9", 3090),
    "large-v2": _Model("f0fe81560cb8b68660e564f55dd99207059c092e", 3090),
    "large-v3": _LARGE,
    "large": _LARGE,
    "distil-small.en": _Model("ef77d90526ccd62cde3808ee70626a01e5cf83e4", 336),
    "distil-medium.en": _Model("80ddfce281f77766d8943d63109199fc8145dfa5", 792),
    "distil-large-v2": _Model("fe9b404fc56de3f7c38606ef9ba6fd83526d05e4", 1516),
    "distil-large-v3": _Model("c3058b475261292e64a0412df1d2681c06260fab", 1517),
    "distil-large-v3.5": _Model("9793ccc07920e0f830e1dba0343efcdf0ef8c903", 1517),
    "large-v3-turbo": _TURBO,
    "turbo": _TURBO,
}


def describe(name: str) -> Download:
    """Say what fetching a model means. Quick: it looks at the disk and loads nothing."""
    return Download(
        id=LISTENING,
        name=_WHAT if name == "base.en" else f"{_WHAT} “{name}”",
        about=_ABOUT,
        size_mb=_MODELS[name].size_mb if name in _MODELS else 0,
        hosts=(host_of(_HUB),),
        here=find_model(name) is not None,
    )


def find_model(name: str) -> Path | None:
    """Return the folder of a model that is here, whoever fetched it."""
    if Path(name).is_absolute():
        return Path(name) if (Path(name) / "model.bin").exists() else None
    model = _MODELS.get(name)
    if model is None or not model.files:
        return _kept_by_the_library(name, model)
    if all((_folder(name) / file).exists() for file in model.files):
        return _folder(name)
    # Where the library has put it, for those who had it before we fetched it ourselves.
    kept = models_dir().glob(f"models--Systran--faster-whisper-{name}/snapshots/*/model.bin")
    return next((path.parent for path in kept), None)


def _kept_by_the_library(name: str, model: _Model | None) -> Path | None:
    from faster_whisper.utils import download_model

    # Without a revision: the one it was fetched at before we named any.
    for revision in filter(None, (model and model.revision, "main")):
        with contextlib.suppress(OSError, ValueError):  # not here, or no model of that name
            return Path(
                download_model(
                    name, cache_dir=str(models_dir()), local_files_only=True, revision=revision
                )
            )
    return None


def fetch_model(name: str, progress: Progress) -> Path:
    """Fetch a model unless it is here, and return its folder."""
    if found := find_model(name):
        return found
    model = _MODELS.get(name)
    if model and model.files:
        source = f"{_HUB}/Systran/faster-whisper-{name}/resolve/{model.revision}"
        for file, digest in model.files.items():
            target = _folder(name) / file
            fetch(f"{source}/{file}", target, sha256=digest, progress=progress, what=_WHAT)
        return _folder(name)
    return _through_the_library(name, model, progress)


def _through_the_library(name: str, model: _Model | None, progress: Progress) -> Path:
    """Have the library fetch it: at a fixed revision if we know the model, else as it is now."""
    from faster_whisper.utils import download_model
    from huggingface_hub.errors import RepositoryNotFoundError

    allow(_HUB, f"download the listening model {name}")
    progress.update("download", 0, 0, f"{_WHAT} {name}, from {host_of(_HUB)}")
    try:
        folder = download_model(
            name, cache_dir=str(models_dir()), revision=model.revision if model else None
        )
    except (ValueError, RepositoryNotFoundError) as error:
        raise RecogniserError(
            f"There is no listening model called “{name}”. {WHAT_ELSE}"
        ) from error
    except (OSError, httpx.HTTPError) as error:
        raise DownloadError(
            f"Could not download the listening model {name} from {host_of(_HUB)}: {error}"
        ) from error
    return Path(folder)


def _folder(name: str) -> Path:
    return models_dir() / "listening" / name
