"""The far side of a worker: runs inside an engine's private environment.

Must not import Recitara, which is not installed there. Started by ``host.Worker`` as
``python guest.py guests/<engine>.py``. The protocol is one JSON object per line:

    to us:   {"id": 7, "method": "speak", "params": {...}}
    from us: {"id": 7, "result": {...}}   or   {"id": 7, "error": "what went wrong"}

An engine script defines a function per method, each taking the parameters as keywords
and returning ``None``, a dictionary, or ``(samples, sample_rate)`` for speech. Stdout
belongs to the protocol, so everything libraries print goes to stderr.
"""

import base64
import json
import os
import runpy
import sys
import traceback
from typing import Any


def as_json(result: Any) -> Any:
    """Turn a one-dimensional float array into something JSON can carry."""
    if not isinstance(result, tuple):
        return result
    samples, sample_rate = result
    data = samples.astype("<f4").tobytes()
    return {"audio": base64.b64encode(data).decode("ascii"), "sample_rate": int(sample_rate)}


def main() -> None:
    """Answer requests until stdin closes."""
    replies = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    methods = runpy.run_path(sys.argv[1])
    for line in sys.stdin:
        request = json.loads(line)
        reply = {"id": request["id"]}
        try:
            reply["result"] = as_json(methods[request["method"]](**request["params"]))
        except Exception as error:
            traceback.print_exc()
            reply["error"] = f"{type(error).__name__}: {error}"
        replies.write(json.dumps(reply) + "\n")
        replies.flush()


if __name__ == "__main__":
    main()
