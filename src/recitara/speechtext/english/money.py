"""Prices, including the pounds, shillings and pence of old England."""

import re

from recitara.speechtext.english.context import MONTH, word_before
from recitara.speechtext.english.numbers import cardinal, decimal
from recitara.speechtext.rules import Rule, ends_sentence

_CURRENCIES = {
    "£": ("pound", "pounds", "pence"),
    "$": ("dollar", "dollars", "cents"),
    "€": ("euro", "euros", "cents"),
}
_PENCE = {
    1: "one penny",
    2: "twopence",
    3: "threepence",
    4: "fourpence",
    5: "fivepence",
    6: "sixpence",
    7: "sevenpence",
    8: "eightpence",
    9: "ninepence",
    10: "tenpence",
    11: "elevenpence",
}
_FRACTIONS = {"½": "halfpenny", "¼": "farthing", "¾": "three farthings"}
_SEVERAL = frozenset(("of", "two", "three", "four", "the", "all", "his", "her", "my", "no"))
_SCALES = {"m": "million", "bn": "billion", "k": "thousand"}
_COIN_PARTS = "".join(_FRACTIONS)
_AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
_SMALL_COINS = rf"(?P<pence>\d{{1,2}})?\s?(?P<fraction>[{_COIN_PARTS}])?\s?d\b\.?"
_THEN_PENCE = rf"(?:[,.]?\s?(?=[\d½¼¾]){_SMALL_COINS})?"


def _price(match: re.Match[str]) -> str:
    one, many, small = _CURRENCIES[match["sign"]]
    article, amount, cents = match["article"] or "", match["amount"] or "0", match["cents"] or ""
    unit = one if _is_attributive(match) else many
    if match["scale"]:
        scale = _SCALES.get(match["scale"], match["scale"])
        return f"{article}{decimal(f'{amount}.{cents}'.rstrip('.'))} {scale} {unit}"
    if cents and len(cents) != 2:
        return f"{article}{decimal(f'{amount}.{cents}')} {unit}"
    if amount == "1":
        unit = one
    parts = [f"{decimal(amount)} {unit}"] if amount != "0" or not int(cents or 0) else []
    if int(cents or 0):
        parts.append(f"{cardinal(int(cents))} {small}")
    return article + " and ".join(parts)


def _is_attributive(match: re.Match[str]) -> bool:
    """Whether it is 'a five pound note' rather than 'five pounds'."""
    rest = match.string[match.end() :]
    if match["article"] and re.match(r"\s[a-z]", rest):
        return True
    return re.match(r"-\w|\s(?:note|bill|cheque)s?\b", rest) is not None


def _pence(number: str | None, fraction: str | None) -> str:
    pence = _PENCE.get(int(number), f"{cardinal(int(number))} pence") if number else ""
    part = _FRACTIONS[fraction] if fraction else ""
    if pence and part:
        return f"{pence} {part}"
    return pence or (part if " " in part else f"one {part}")


def _old_money(match: re.Match[str]) -> str:
    found = match.groupdict()
    pounds, shillings, pence, fraction = map(
        found.get, ("pounds", "shillings", "pence", "fraction")
    )
    if _is_something_else(match, pounds, shillings, pence):
        return match[0]
    parts = []
    if pounds:
        parts.append(f"{decimal(pounds)} {'pound' if pounds == '1' else 'pounds'}")
    if shillings:
        parts.append(f"{decimal(shillings)} {'shilling' if shillings == '1' else 'shillings'}")
    if pence or fraction:
        parts.append(_pence(pence, fraction))
    stop = "." if match[0].endswith(".") and ends_sentence(match) else ""
    spoken = parts[0] if len(parts) == 1 else f"{' '.join(parts[:-1])} and {parts[-1]}"
    return spoken + stop


def _is_something_else(
    match: re.Match[str], pounds: str | None, shillings: str | None, pence: str | None
) -> bool:
    """'In his 20s.' is an age, 'a pair of 5s.' a hand of cards and 'the 3d.' a date."""
    if pounds:
        return False
    if shillings:
        aged = int(shillings) >= 20 and shillings.endswith("0")
        cards = ends_sentence(match) and word_before(match).lower() in _SEVERAL
        return not pence and (aged or cards)
    before = word_before(match)
    is_date = before == "the" or re.fullmatch(MONTH, before) is not None
    return pence is not None and (int(pence) not in _PENCE or is_date)


RULES = (
    Rule(
        "pounds, shillings and pence",
        re.compile(
            rf"£\s?(?P<pounds>{_AMOUNT})[,.]?\s?(?P<shillings>\d{{1,2}})s\b\.?{_THEN_PENCE}"
        ),
        _old_money,
    ),
    Rule(
        "pounds, shillings and pence",
        re.compile(
            rf"(?<![\w£.])(?P<pounds>{_AMOUNT})l\.(?:\s?(?P<shillings>\d{{1,2}})s\b\.?{_THEN_PENCE})?"
        ),
        _old_money,
    ),
    Rule(
        "shillings and pence",
        re.compile(
            rf"(?<![\w£.])(?P<shillings>\d{{1,3}})s(?:\.|(?=\s\d{{1,2}}\s?d\b)){_THEN_PENCE}"
        ),
        _old_money,
    ),
    Rule(
        "shillings and pence",
        re.compile(r"(?<![\w£.])(?P<shillings>\d{1,3})/-(?!\w)"),
        _old_money,
    ),
    Rule(
        "pence",
        re.compile(rf"(?<![\w£.,])(?=[\d½¼¾]){_SMALL_COINS}(?<=\.)"),
        _old_money,
    ),
    Rule(
        # Without a full stop only where it cannot be an ordinal: '2d' and '3d' may be.
        "pence",
        re.compile(
            rf"(?<![\w£.,/])(?:(?P<pence>1|[4-9]|1[01]|[23](?=d[,;:)]))|(?P<fraction>[{_COIN_PARTS}]))d\b"
        ),
        _old_money,
    ),
    Rule(
        "pence",
        re.compile(r"(?<![\w£.,/])(?:(\d{1,2})[\s-])?1/([24])d\b\.?"),
        lambda match: _pence(match[1], "½" if match[2] == "2" else "¼"),
    ),
    Rule(
        "price",
        re.compile(
            rf"(?P<article>\b[Aa]n?\s)?(?P<sign>[£$€])\s?(?P<amount>{_AMOUNT})?(?:\.(?P<cents>\d+))?"
            r"(?<=\d)(?:\s?(?P<scale>hundred|thousand|million|billion|trillion|m|bn|k)\b)?"
        ),
        _price,
    ),
    Rule(
        "guineas",
        re.compile(rf"(?<![\w£.])({_AMOUNT})\s?gn?s\b\.?"),
        lambda match: f"{decimal(match[1])} guineas" + ("." if ends_sentence(match) else ""),
    ),
    Rule(
        "pence",
        re.compile(r"(?<![\w£$.])(\d{1,2})(p\b|\s?¢)"),
        lambda match: f"{cardinal(int(match[1]))} {'pence' if match[2] == 'p' else 'cents'}",
    ),
)
