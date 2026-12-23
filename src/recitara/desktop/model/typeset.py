"""Dresses plain punctuation for display: curly quotes and real dashes.

Only the look changes. What is read aloud, and every offset, still refers to the text as it is
in the file.
"""

import re

_OPENS_AFTER = re.compile(r"[\s(\[{—–\-“‘\"']")


def typeset(text: str, before: str = "") -> str:
    """Return the text as a printer would set it.

    ``before`` is the character in front of the slice, which decides whether a quotation mark
    opens or closes.
    """
    previous, result = before, []
    for letter in text.replace("--", "—"):
        opens = not previous or _OPENS_AFTER.match(previous)
        if letter == '"':
            result.append("“" if opens else "”")
        elif letter == "'":
            result.append("‘" if opens else "’")
        else:
            result.append(letter)
        previous = letter
    return "".join(result)


def plain_offset(text: str, shown: int) -> int:
    """Turn a position in typeset text back into one in the plain text it was made from.

    Only dashes change their length: two characters become one.
    """
    offset = 0
    for _ in range(shown):
        if offset >= len(text):
            break
        offset += 2 if text.startswith("--", offset) else 1
    return offset
