"""Measures every ready-made voice of an engine, for ``scripts/build_voice_tables.py``.

Development tool, not part of Recitara. Each voice reads the same passage; we note its
pitch, liveliness, brightness, clarity, pace and whether a recogniser understands it.
Results are appended to a JSON-lines file, so a long run can be stopped and continued.

    python scripts/measure_voices.py kokoro measurements/kokoro.jsonl
    python scripts/measure_voices.py piper measurements/piper.jsonl --slice 112:1016:4
"""

import argparse
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import resample_poly

from recitara.domain.clip import AudioClip
from recitara.domain.voice import EngineVoice
from recitara.paths import models_dir
from recitara.ports import SpeechRequest
from recitara.tts.registry import get_engine

PASSAGE = (
    "The morning was grey and quiet, and nobody in the village had yet lit a lamp. "
    "“You are early,” said the old woman, smiling at the boy beside the gate."
)
RATE = 16000
FRAME = 640  # 40 ms: two periods of the lowest voice we expect
HOP = 160


def voices_of(engine: str) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield the id and engine parameters of every English voice."""
    if engine == "pocket":
        yield from ((card.id, {"voice": card.id}) for card in get_engine("pocket").voices())
        return
    if engine == "kokoro":
        with np.load(models_dir() / "voices-v1.0.bin") as styles:
            names = [name for name in styles if name[:2] in {"af", "am", "bf", "bm"}]
        yield from ((name, {"blend": {name: 1.0}}) for name in names)
        return
    for name in ("norman", "john", "mike"):
        voice = f"en_US-{name}-medium"
        yield f"{voice}/{name}", {"voice": voice, "speaker": name}
    for voice in ("en_GB-vctk-medium", "en_US-libritts_r-medium"):
        config = json.loads((models_dir() / f"{voice}.onnx.json").read_text(encoding="utf-8"))
        for speaker in config["speaker_id_map"]:
            yield f"{voice}/{speaker}", {"voice": voice, "speaker": speaker}


def pitch_track(audio: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return pitch in Hz and periodicity (0 to 1) for each frame with a clear period."""
    frames = np.lib.stride_tricks.sliding_window_view(audio, 2 * FRAME)[::HOP]
    loud = np.sqrt(np.mean(frames**2, axis=1))
    frames = frames[loud > 0.1 * np.percentile(loud, 95)]
    head = frames[:, :FRAME]
    lags = np.arange(RATE // 450, RATE // 60)
    energy = np.sum(head**2, axis=1)
    scores = np.stack(
        [
            np.sum(head * frames[:, lag : lag + FRAME], axis=1)
            / np.sqrt(energy * np.sum(frames[:, lag : lag + FRAME] ** 2, axis=1) + 1e-12)
            for lag in lags
        ],
        axis=1,
    )
    # Twice the period fits just as well as the period, so prefer the shortest good lag.
    good = scores >= (0.92 * scores.max(axis=1, keepdims=True))
    first = np.argmax(good, axis=1)
    for _ in range(12):  # climb from the edge of the peak to its top
        ahead = np.minimum(first + 1, len(lags) - 1)
        first = np.where(
            scores[np.arange(len(first)), ahead] > scores[np.arange(len(first)), first],
            ahead,
            first,
        )
    best = scores[np.arange(len(first)), first]
    voiced = best > 0.6
    return RATE / lags[first[voiced]], best[voiced]


def describe(clip: AudioClip) -> dict[str, float]:
    """Measure one reading of the passage."""
    audio = resample_poly(clip.samples.astype(np.float64), RATE, clip.sample_rate)
    pitch, periodicity = pitch_track(audio)
    median = float(np.median(pitch))
    spread = 12 * np.log2(pitch / median)
    spectrum = np.abs(np.fft.rfft(audio)) ** 2
    hertz = np.fft.rfftfreq(len(audio), 1 / RATE)
    high = spectrum[(hertz > 2000) & (hertz < 7000)].sum()
    low = spectrum[(hertz > 80) & (hertz < 1000)].sum()
    clear = float(np.median(np.minimum(periodicity, 0.999)))
    frames = audio[: len(audio) // 160 * 160].reshape(-1, 160)
    level = np.sqrt(np.mean(frames**2, axis=1))
    return {
        "pitch_hz": round(median, 1),
        "liveliness_st": round(float(np.percentile(spread, 90) - np.percentile(spread, 10)), 2),
        "brightness_db": round(float(10 * np.log10(high / low)), 1),
        "clarity_db": round(float(10 * np.log10(clear / (1 - clear))), 1),
        "floor_db": round(float(20 * np.log10(np.percentile(level, 5) / level.max() + 1e-6)), 1),
        "words_per_minute": round(len(PASSAGE.split()) / clip.duration_s * 60, 1),
    }


def word_errors(heard: str) -> float:
    """Share of the passage's words that were misheard, dropped or added."""
    wanted, got = (re.findall(r"[a-z']+", text.lower()) for text in (PASSAGE, heard))
    row = list(range(len(got) + 1))
    for i, word in enumerate(wanted, 1):
        previous, row[0] = row[:], i
        for j, other in enumerate(got, 1):
            row[j] = min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (word != other))
    return row[-1] / len(wanted)


def main() -> None:
    """Measure the requested slice of an engine's voices."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["kokoro", "piper", "pocket"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--slice", default=":", help="which voices, as first:end:step")
    parser.add_argument("--recogniser", default="base.en", help="faster-whisper model")
    options = parser.parse_args()

    from faster_whisper import WhisperModel

    ears = WhisperModel(options.recogniser, compute_type="int8", download_root=str(models_dir()))
    engine = get_engine(options.engine)
    options.output.parent.mkdir(parents=True, exist_ok=True)
    part = slice(*(int(number) if number else None for number in options.slice.split(":")))
    chosen = list(voices_of(options.engine))[part]
    with options.output.open("a", encoding="utf-8") as output:
        for name, params in chosen:
            voice = EngineVoice(engine=options.engine, params=params)
            clip = engine.synthesise(SpeechRequest(text=PASSAGE, voice=voice))
            audio = resample_poly(clip.samples, RATE, clip.sample_rate).astype(np.float32)
            segments, _ = ears.transcribe(audio, beam_size=1)
            errors = word_errors(" ".join(segment.text for segment in segments))
            entry = {"id": name, **describe(clip), "word_errors": round(errors, 3)}
            output.write(json.dumps(entry) + "\n")
            output.flush()


if __name__ == "__main__":
    main()
