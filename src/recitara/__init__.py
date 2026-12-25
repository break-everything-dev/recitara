"""Recitara: turn books into full-cast audiobooks, word for word."""

import os

__version__ = "0.1.0"

# Recitara collects nothing, and neither may the libraries it brings along. Each of these looks at
# its variable only once, when it is loaded, so they are set before anything else can happen.
# Processes that we start inherit them.
os.environ.update(
    {
        "ORT_DISABLE_TELEMETRY": "1",  # ONNX Runtime reports to Microsoft otherwise
        "HF_HUB_DISABLE_TELEMETRY": "1",  # Hugging Face: which libraries are installed
        "GRADIO_ANALYTICS_ENABLED": "False",  # comes along with two of the large engines
        "DO_NOT_TRACK": "1",  # for whatever else goes by it
    }
)
