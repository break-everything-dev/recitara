"""How fast a speech engine was, in words both interfaces share."""

import io
import wave


def how_fast(recording: bytes, took_s: float) -> str:
    """Compare a WAV file with the time it took to make, loading the engine included."""
    with wave.open(io.BytesIO(recording)) as sound:
        length = sound.getnframes() / sound.getframerate()
    return (
        f"{length:.1f} s of speech in {took_s:.1f} s, loading included "
        f"({length / max(took_s, 0.001):.1f} times as fast as speaking)."
    )
