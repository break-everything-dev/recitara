"""Serves the web app that was built into the package."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response

STATIC_DIR = Path(__file__).parent / "static"

# Windows lets any program change what ".js" means, and browsers run scripts of no other type.
mimetypes.add_type("text/javascript", ".js")

_NOT_BUILT = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Recitara</title>
<style>
  body { font: 1.05rem/1.6 system-ui, sans-serif; max-width: 36rem; margin: 15vh auto }
  code { background: #8882; padding: .15em .4em; border-radius: .3em }
  :root { color-scheme: light dark }
</style>
<h1>Recitara is running</h1>
<p>The web app has not been built yet. In the project folder, run</p>
<p><code>cd web &amp;&amp; npm ci &amp;&amp; npm run build</code></p>
<p>and reload this page. The command line works without it: try <code>recitara --help</code>.</p>
</html>
"""


def add_web_app(app: FastAPI, folder: Path = STATIC_DIR) -> None:
    """Answer everything outside ``/api`` with the web app. Add this last."""

    @app.get("/{path:path}", include_in_schema=False)
    def web_app(path: str) -> Response:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "There is nothing at this address.")
        index = folder / "index.html"
        if not index.is_file():
            return HTMLResponse(_NOT_BUILT)
        file = (folder / path).resolve()
        if path and file.is_file() and file.is_relative_to(folder.resolve()):
            # Built files under assets/ carry a digest in their name and never change.
            lasting = path.startswith("assets/")
            caching = "public, max-age=31536000, immutable" if lasting else "no-cache"
            return FileResponse(file, headers={"Cache-Control": caching})
        if Path(path).suffix:
            raise HTTPException(404, "There is nothing at this address.")
        # Any other address is a page of the app, which finds its own way.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
