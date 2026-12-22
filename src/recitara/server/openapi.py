"""The API description, made for generating TypeScript types from it.

``python -m recitara.server.openapi FILE`` writes it without starting a server.
"""

import json
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

_PREFIX = "#/components/schemas/"


def describe(app: FastAPI) -> dict[str, Any]:
    """Return the OpenAPI document of ``app``."""
    if app.openapi_schema is None:
        document = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
            separate_input_output_schemas=False,
        )
        _mark_what_is_always_sent(document)
        app.openapi_schema = document
    return app.openapi_schema


def _mark_what_is_always_sent(document: dict[str, Any]) -> None:
    """Mark every field of every answer as required.

    A field with a default may be left out of a request, so it is described as optional.
    But the server never leaves it out, and a type full of ``| undefined`` helps nobody.
    """
    schemas = document["components"]["schemas"]
    responses = [
        operation["responses"] for path in document["paths"].values() for operation in path.values()
    ]
    waiting, seen = list(_references(responses)), set()
    while waiting:
        name = waiting.pop()
        if name not in seen:
            seen.add(name)
            waiting += _references(schemas[name])
    for name in seen:
        if properties := schemas[name].get("properties"):
            schemas[name]["required"] = list(properties)


def _references(node: object) -> Iterator[str]:
    if isinstance(node, dict):
        target = node.get("$ref")
        if isinstance(target, str) and target.startswith(_PREFIX):
            yield target.removeprefix(_PREFIX)
        for value in node.values():
            yield from _references(value)
    elif isinstance(node, list):
        for value in node:
            yield from _references(value)


def main() -> None:
    """Write the document to the file named on the command line."""
    from recitara.project.jobs import JobRunner
    from recitara.server.app import create_app

    with tempfile.TemporaryDirectory() as folder:
        runner = JobRunner(Path(folder) / "jobs.json")
        document = describe(create_app(runner=runner))
        runner.close()
    text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    Path(sys.argv[1]).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
