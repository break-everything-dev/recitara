"""Guessing how a text file was saved."""

import codecs

_BOMS = (
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


def decode(data: bytes) -> str:
    """Decode a text file: by its byte-order mark, else UTF-8, else the Windows code page."""
    for bom, name in _BOMS:
        if data.startswith(bom):
            return data.decode(name, errors="replace")
    head = data[:4000]
    if head and head.count(0) > len(head) // 4:  # UTF-16 without a mark
        first_is_zero = head[0::2].count(0) > head[1::2].count(0)
        return data.decode("utf-16-be" if first_is_zero else "utf-16-le", errors="replace")
    for name in ("utf-8", "cp1252"):
        try:
            return data.decode(name)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")  # every byte means something here
