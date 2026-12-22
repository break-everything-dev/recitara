"""Signs that stand for a word."""

import re

from recitara.speechtext.rules import Rule

RULES = (
    Rule("section", re.compile(r"§§\s?"), lambda _: "sections "),
    Rule("section", re.compile(r"§\s?"), lambda _: "section "),
    Rule("number", re.compile(r"#\s?(?=\d)"), lambda _: "number "),
    Rule("ampersand", re.compile(r"\s?&\s?"), lambda _: " and "),
    Rule("at", re.compile(r"\s?@\s?"), lambda _: " at "),
    Rule("plus", re.compile(r"(?<=\w)\s?\+\s?(?=\w)"), lambda _: " plus "),
    Rule("times", re.compile(r"\s?×\s?(?=\w)"), lambda _: " times "),
    Rule("equals", re.compile(r"\s?=\s?(?=\w)"), lambda _: " equals "),
    Rule("slash", re.compile(r"(?<=[^\W\d_])/(?=[^\W\d_])"), lambda _: " "),
)

LEFTOVERS = (Rule("leftover", re.compile(r"[#+=×/⁄]"), lambda _: " "),)
"""Applied last, because numbers use some of these signs as well."""
