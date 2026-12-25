"""What kinds of files can come out, and how good they are."""

from typing import Any, NamedTuple

from recitara.contract.wording.format import join
from recitara.domain.settings import AudioFormat, OutputSettings


class Format(NamedTuple):
    """A kind of file, in a few words."""

    format: AudioFormat
    label: str
    about: str
    common: bool = False
    """One of those most people want; the others are one step further in."""
    lossless: bool = False


FORMATS = (
    Format(AudioFormat.MP3, "MP3", "Plays everywhere.", common=True),
    Format(AudioFormat.M4B, "M4B audiobook", "One file with chapter marks.", common=True),
    Format(AudioFormat.OPUS, "Opus", "Smallest files, for newer players."),
    Format(AudioFormat.M4A, "M4A", "For Apple devices."),
    Format(AudioFormat.FLAC, "FLAC", "Lossless and compressed.", lossless=True),
    Format(AudioFormat.WAV, "WAV", "Lossless and very large, for editing.", lossless=True),
)

_QUALITIES = {64: "Small", 128: "Good", 192: "Very good", 320: "Best"}
_RESOLUTIONS = {
    (44100, 16): "CD, 44.1 kHz and 16 bit",
    (48000, 24): "Studio, 48 kHz and 24 bit",
    (96000, 24): "High resolution, 96 kHz and 24 bit",
    (192000, 24): "Highest resolution, 192 kHz and 24 bit",
}


def format_choices(output: OutputSettings, *, common: bool) -> list[dict[str, Any]]:
    """Return the formats to tick. The last one that is ticked has to stay."""
    return [
        {
            "format": kind.format.value,
            "label": kind.label,
            "about": _about(kind, output),
            "on": kind.format in output.formats,
            "fixed": output.formats == (kind.format,),
        }
        for kind in FORMATS
        if kind.common is common
    ]


def _about(kind: Format, output: OutputSettings) -> str:
    """Say how many files the usual kind leads to: that is what people wonder about first."""
    if kind.format is not AudioFormat.MP3:
        return kind.about
    many = "One file per chapter." if output.one_file_per_chapter else "One file for the book."
    return f"{kind.about} {many}"


def with_format(output: OutputSettings, kind: AudioFormat, *, on: bool) -> tuple[AudioFormat, ...]:
    """Return the formats after one was ticked or not. Without any there would be nothing left."""
    if on:
        return output.formats if kind in output.formats else (*output.formats, kind)
    return tuple(f for f in output.formats if f is not kind) or output.formats


def qualities(output: OutputSettings) -> list[dict[str, Any]]:
    """Return what to choose from for files that lose something, by kbit/s."""
    known = dict(_QUALITIES)
    known.setdefault(output.bitrate_kbps, "Your own setting")
    return [
        {"value": rate, "text": f"{name}, {rate} kbit/s"} for rate, name in sorted(known.items())
    ]


def resolution(output: OutputSettings) -> str:
    """Return the resolution as one value, "44100/16"."""
    return f"{output.sample_rate}/{output.bit_depth}"


def resolutions(output: OutputSettings) -> list[dict[str, Any]]:
    """Return what to choose from for the resolution."""
    known = dict(_RESOLUTIONS)
    own = (output.sample_rate, output.bit_depth)
    known.setdefault(own, f"Your own setting, {own[0] / 1000:g} kHz and {own[1]} bit")
    return [
        {"value": f"{rate}/{depth}", "text": name} for (rate, depth), name in sorted(known.items())
    ]


def resolution_hint(output: OutputSettings) -> str:
    """Say for which files the resolution counts, and what changing it costs."""
    lossless = {kind.format for kind in FORMATS if kind.lossless}
    where = (
        "24 bit applies to FLAC and WAV."
        if lossless & set(output.formats)
        else "24 bit needs FLAC or WAV."
    )
    return f"{where} Finished chapters are put together again, nothing is spoken anew."


def in_words(output: OutputSettings) -> str:
    """Return "MP3 and M4B"."""
    return join([kind.value.upper() for kind in output.formats])
