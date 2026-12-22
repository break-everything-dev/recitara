"""Splits text that is too long for one request, at the least audible place."""

import re

# From least to most noticeable when a pause falls there.
_BOUNDARIES = (
    re.compile(r"(?<=[.!?…])[\"'”’)\]]*\s+"),
    re.compile(r"(?<=[;:—])\s*"),
    re.compile(r"(?<=,)\s+"),
    re.compile(r"\s+"),
)


def split_text(text: str, max_chars: int) -> list[str]:
    """Return ``text`` in pieces of at most ``max_chars``, losing nothing but whitespace.

    Renderers plan their utterances around an engine's limit, so this is a safety net: it
    makes sure that a long sentence is said in two breaths rather than cut off.
    """
    return _split(text.strip(), max_chars, 0)


def with_ending(text: str, *, is_last: bool = True) -> str:
    """Close ``text`` with a full stop, or a comma if more follows, unless it has an ending.

    Neural voices learned from whole sentences. A title such as "BY" that just stops came
    out 25 dB too quiet; "BY." is as loud as everything else.
    """
    letters = text.rstrip("\"'”’)]» ")
    if not letters or not letters[-1].isalnum():
        return text
    return f"{text}." if is_last else f"{text},"


def _split(text: str, limit: int, level: int) -> list[str]:
    if len(text) <= limit:
        return [text] if text else []
    if level == len(_BOUNDARIES):
        return [text[at : at + limit] for at in range(0, len(text), limit)]
    pieces: list[str] = []
    for part in _parts(text, _BOUNDARIES[level]):
        joined = f"{pieces[-1]}{part}" if pieces else part
        if pieces and len(joined.strip()) <= limit:
            pieces[-1] = joined
        else:
            pieces.append(part)
    return [fragment for piece in pieces for fragment in _split(piece.strip(), limit, level + 1)]


def _parts(text: str, boundary: re.Pattern[str]) -> list[str]:
    """Cut after every boundary, keeping its characters with the text before it."""
    ends = [match.end() for match in boundary.finditer(text)]
    return [text[a:b] for a, b in zip([0, *ends], [*ends, len(text)], strict=True) if b > a]
