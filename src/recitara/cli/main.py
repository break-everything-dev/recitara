"""Entry point of the ``recitara`` command."""

import typer

app = typer.Typer(no_args_is_help=True, help="Turn books into full-cast audiobooks.")


@app.callback()
def main() -> None:
    """Turn books into full-cast audiobooks, word for word."""
