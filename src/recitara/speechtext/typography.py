"""Clean-up that does not depend on the language: markup, dashes, dots and spaces."""

import re
import unicodedata

_INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"))
_LETTERFORMS = str.maketrans(
    {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st", "ſ": "s"}
)
_DASHES = str.maketrans({"―": "—", "‒": "–", "‐": "-", "‑": "-", "−": "-"})
_UNSPOKEN = re.compile(r"[*†‡|\\<>^~{}•■□◆®™©¶]")
_TERMINAL = ".!?…:;,"


def tidy(text: str) -> str:
    """Return ``text`` with one way of writing each mark and without stray markup.

    Dashes come out as '—', and as '——' where a printer left a blank: 'Mr. B——'.
    """
    text = unicodedata.normalize("NFC", text).translate(_INVISIBLE)
    text = text.translate(_LETTERFORMS).translate(_DASHES)
    text = re.sub(r"_{2,}|-{4,}|—{2,}", "——", text)
    text = re.sub(r"-{2,3}|(?<=\s)[-–](?=\s)|–{2,}", "—", text)
    text = re.sub(r"=(\w[^=\n]*)=", r"\1", text).replace("_", "")
    text = _UNSPOKEN.sub("", text)
    text = re.sub(r"[’ʼ](?=\w)", "'", text)
    # A blank line without punctuation, as after a title, is still a stop to the ear.
    text = re.sub(r"(\w)[ \t]*\n\s*\n\s*(?=\S)", r"\1. ", text)
    return re.sub(r"\s+", " ", text).strip()


def punctuate(text: str) -> str:
    """Return ``text`` with the pauses written the way speech engines hear them.

    Engines ignore a dash that is glued to its neighbours, and three full stops are three
    sentence ends to some of them.
    """
    text = text.replace("[", "(").replace("]", ")")
    text = re.sub(r"\s*(?:\.\s?){2,}\.?(?=\s|\w|$|[”\"'’)!?,;—])", "… ", text)
    text = re.sub(r"\s*—+\s*", " — ", text)
    text = re.sub(rf"([{re.escape(_TERMINAL)}])\s—(?=\s)", r"\1", text)
    text = re.sub(r"—\s([,.;:!?])", r"\1", text)
    text = re.sub(r"\s+([,.;:!?…)”’])", r"\1", text)
    text = re.sub(r"([(“‘])\s+", r"\1", text)
    text = re.sub(r"([—…])\s+([\"'](?:[\s.,;:!?)]|$))", r"\1\2", text)
    text = re.sub(r"(?<=\w)–(?=\w)", "-", text)
    text = re.sub(r"\(\s*\)", "", text)
    return re.sub(r"\s+", " ", text).strip()
