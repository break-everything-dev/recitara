"""Keeps the memory of neural engines flat while they work, and hands it back afterwards.

Left alone, ONNX Runtime keeps a pool as large as everything it ever needed at once. Since
no two sentences are equally long, the pool grows from chapter to chapter.
"""

import contextlib
import ctypes
import gc
import importlib
import sys
from pathlib import Path
from typing import Any

_PROVIDERS = ("CUDAExecutionProvider", "CPUExecutionProvider")


def open_model(path: Path) -> Any:
    """Load an ONNX model that takes memory only while it is computing."""
    onnxruntime = importlib.import_module("onnxruntime")
    options = onnxruntime.SessionOptions()
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    available = onnxruntime.get_available_providers()
    providers = [name for name in _PROVIDERS if name in available]
    return onnxruntime.InferenceSession(str(path), options, providers=providers)


def give_back() -> None:
    """Return freed memory to the system, once nothing refers to a model any more.

    On Linux the C library would otherwise keep it: half a gigabyte after one chapter.
    """
    gc.collect()
    if sys.platform == "linux":
        with contextlib.suppress(OSError, AttributeError):  # not every C library has it
            ctypes.CDLL(None).malloc_trim(0)
