"""Turning lossless masters into one finished file."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import soundfile

from recitara.domain.settings import AudioFormat, OutputSettings
from recitara.export.ffmpeg import run
from recitara.export.tags import ffmetadata, picture_block
from recitara.ports import RecitaraError

_LOSSY_RATES = {
    AudioFormat.MP3: (16000, 22050, 24000, 32000, 44100, 48000),
    AudioFormat.M4A: (16000, 22050, 24000, 32000, 44100, 48000),
    AudioFormat.M4B: (16000, 22050, 24000, 32000, 44100, 48000),
    AudioFormat.OPUS: (16000, 24000, 48000),
}
_MUXERS = {
    AudioFormat.MP3: "mp3",
    AudioFormat.M4A: "ipod",
    AudioFormat.M4B: "ipod",
    AudioFormat.OPUS: "opus",
    AudioFormat.FLAC: "flac",
    AudioFormat.WAV: "wav",
}
_WITH_PICTURE_STREAM = (AudioFormat.MP3, AudioFormat.M4A, AudioFormat.M4B, AudioFormat.FLAC)


@dataclass(frozen=True)
class Master:
    """A master file and what is in it."""

    path: Path
    frames: int
    rate: int
    channels: int
    subtype: str

    @property
    def duration_s(self) -> float:
        """Exact length, from the number of samples."""
        return self.frames / self.rate


def probe(path: Path) -> Master:
    """Read the header of a master."""
    try:
        info = soundfile.info(str(path))
    except (OSError, RuntimeError) as error:
        raise RecitaraError(f"The chapter audio {path.name} cannot be read.") from error
    return Master(path, info.frames, info.samplerate, info.channels, info.subtype)


def join_list(masters: Sequence[Master], work: Path) -> Path:
    """Write the list from which ffmpeg reads several masters as one.

    The list needs files of one shape, so any that differ are converted first.
    """
    paths = [master.path for master in masters]
    if len({(m.rate, m.channels, m.subtype, m.path.suffix) for m in masters}) > 1:
        shape = ["-ar", str(masters[0].rate), "-ac", str(max(m.channels for m in masters))]
        paths = [work / f"same-{number}.wav" for number in range(len(masters))]
        for master, path in zip(masters, paths, strict=True):
            run(["-i", str(master.path), *shape, "-c:a", "pcm_f32le", str(path)])
    quoted = (str(path.resolve()).replace("'", "'\\''") for path in paths)
    lines = [f"file '{path}'" for path in quoted]
    listing = work / "join.txt"
    listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return listing


def encode(
    source: Sequence[str],
    target: Path,
    format_: AudioFormat,
    settings: OutputSettings,
    *,
    channels: int,
    tags: dict[str, str],
    marks: Sequence[tuple[str, float, float]] = (),
    cover: Path | None = None,
    work: Path,
) -> Path:
    """Encode the input given by the ffmpeg arguments ``source`` into ``target``."""
    if cover and format_ is AudioFormat.OPUS:
        tags = {**tags, "METADATA_BLOCK_PICTURE": picture_block(cover)}
    metadata = work / "metadata.txt"
    metadata.write_text(ffmetadata(tags, marks), encoding="utf-8")
    picture = cover if format_ in _WITH_PICTURE_STREAM else None
    args = [*source, "-f", "ffmetadata", "-i", str(metadata)]
    if picture:
        args += ["-i", str(picture), "-map", "2:v", "-c:v", "copy"]
        args += ["-disposition:v", "attached_pic"]
        args += ["-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)"]
    args += ["-map", "0:a", "-map_metadata", "1", "-map_chapters", "1" if marks else "-1"]
    args += _codec(format_, settings, channels)
    # Written beside the target and renamed, so that a half-written file never looks done.
    partial = target.with_name(f".{target.name}.part")
    try:
        run([*args, "-f", _MUXERS[format_], str(partial)])
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def _codec(format_: AudioFormat, settings: OutputSettings, channels: int) -> list[str]:
    rate = settings.sample_rate
    if rates := _LOSSY_RATES.get(format_):
        rate = max((r for r in rates if r <= rate), default=rates[0])
    bitrate = settings.bitrate_kbps
    resample = f"aresample={rate}"
    if format_ is AudioFormat.MP3:
        extra = ["-c:a", "libmp3lame", "-b:a", f"{bitrate}k", "-id3v2_version", "3"]
    elif format_ is AudioFormat.OPUS:
        extra = ["-c:a", "libopus", "-b:a", f"{min(bitrate, 256 * channels)}k"]
    elif format_ in (AudioFormat.M4A, AudioFormat.M4B):
        extra = ["-c:a", "aac", "-b:a", f"{bitrate}k", "-movflags", "+faststart"]
    else:
        deep = settings.bit_depth == 24
        if not deep:
            resample += ":osf=s16:dither_method=triangular"
        if format_ is AudioFormat.WAV:
            extra = ["-c:a", "pcm_s24le" if deep else "pcm_s16le", "-rf64", "auto"]
        else:
            extra = ["-c:a", "flac", "-sample_fmt", "s32" if deep else "s16"]
            extra += ["-bits_per_raw_sample", "24"] if deep else []
    return ["-af", resample, *extra]
