"""Gives memory back to the system once models are gone."""

import ctypes
import gc
import sys


def give_back() -> None:
    """Free what released models leave behind.

    Measured with Kokoro and Whisper on Linux: 942 MB while they are loaded, 848 MB
    after closing them, 256 MB after this. The C library keeps freed memory for later use,
    and there may be no later use.
    """
    gc.collect()  # Models are often part of a cycle, which nothing else would end soon.
    if sys.platform == "linux":
        trim = getattr(ctypes.CDLL(None), "malloc_trim", None)  # Only glibc has it.
        if trim is not None:
            trim(0)
