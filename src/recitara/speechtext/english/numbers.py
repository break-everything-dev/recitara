"""Numbers as English words. Pure functions, no text handling."""

_ONES = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
    "nineteen",
)  # fmt: skip
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_SCALES = ("", "thousand", "million", "billion", "trillion")
_IRREGULAR_ORDINALS = {
    "one": "first",
    "two": "second",
    "three": "third",
    "five": "fifth",
    "eight": "eighth",
    "nine": "ninth",
    "twelve": "twelfth",
}
_MOST_DIGITS = 3 * len(_SCALES)


def cardinal(number: int) -> str:
    """Return '1066' as 'one thousand and sixty-six'."""
    if number < 20:
        return _ONES[number]
    if number < 100:
        tens, ones = divmod(number, 10)
        return _TENS[tens] + (f"-{_ONES[ones]}" if ones else "")
    if number < 1000:
        hundreds, rest = divmod(number, 100)
        return f"{_ONES[hundreds]} hundred" + (f" and {cardinal(rest)}" if rest else "")
    words, rest = [], number
    for power in range(len(_SCALES) - 1, 0, -1):
        count, rest = divmod(rest, 1000**power)
        if count:
            words.append(f"{cardinal(count)} {_SCALES[power]}")
    if rest:
        words.append(f"and {cardinal(rest)}" if rest < 100 else cardinal(rest))
    return " ".join(words)


def ordinal(number: int) -> str:
    """Return '21' as 'twenty-first'."""
    words = cardinal(number)
    head, separator, last = words.rpartition("-" if "-" in words.split()[-1] else " ")
    if last in _IRREGULAR_ORDINALS:
        last = _IRREGULAR_ORDINALS[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return head + separator + last


def year(number: int) -> str:
    """Return '1905' as 'nineteen oh five', '1900' as 'nineteen hundred'."""
    century, rest = divmod(number, 100)
    if century % 10 == 0 and (rest < 10 or (century == 10 and rest == 0)):
        return cardinal(number)
    if rest == 0:
        return f"{cardinal(century)} hundred"
    return f"{cardinal(century)} {'oh ' if rest < 10 else ''}{cardinal(rest)}"


def digits(text: str) -> str:
    """Return '007' as 'zero zero seven'."""
    return " ".join(_ONES[int(digit)] for digit in text if digit.isdecimal())


def whole(text: str) -> str:
    """Return a run of digits, with or without thousands commas, as a number."""
    bare = text.replace(",", "")
    if len(bare) > _MOST_DIGITS or (len(bare) > 1 and bare.startswith("0")):
        return digits(bare)
    return cardinal(int(bare))


def decimal(text: str) -> str:
    """Return '3.14' as 'three point one four', and whole numbers as ``whole`` does."""
    integer, _, fraction = text.partition(".")
    words = whole(integer) if integer else ""
    return f"{words} point {digits(fraction)}".strip() if fraction else words


def plural(word: str) -> str:
    """Return 'ninety' as 'nineties', 'hundred' as 'hundreds'."""
    return word[:-1] + "ies" if word.endswith("y") else word + "s"
