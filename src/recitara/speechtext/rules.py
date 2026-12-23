"""The machinery every language shares: named rewrite rules, applied in order."""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Rule:
    """One way of writing something and how to say it.

    ``say`` returns the matched text unchanged when the context turns out not to fit, so a
    pattern may be generous as long as its function is careful.
    """

    name: str
    pattern: re.Pattern[str]
    say: Callable[[re.Match[str]], str]


@dataclass(frozen=True, slots=True)
class Expansion:
    """A record of one rewrite, for debugging a reading that sounds wrong."""

    rule: str
    written: str
    spoken: str


@dataclass(frozen=True, slots=True)
class Language:
    """Everything needed to read a language aloud and to compare two readings."""

    rules: tuple[Rule, ...] = ()
    heading_rules: tuple[Rule, ...] = ()
    """Applied first, and only when the text is known to be a heading."""
    comparable: Callable[[str], list[str]] = lambda word: [word]
    """Maps one lower-case word to its standard spelling, possibly as several words."""
    fluent: Callable[[str], str] = lambda text: text
    """Takes out what is said but not compared: "w-w-what" is "what"."""


def vocabulary(words: str) -> frozenset[str]:
    """Return the space-separated ``words`` as a set. Easier on the eye than a hundred quotes."""
    return frozenset(words.split())


def rewrite(text: str, rules: Iterable[Rule], log: list[Expansion] | None = None) -> str:
    """Apply ``rules`` in order, noting every change in ``log`` if one is given."""
    for rule in rules:
        text = rule.pattern.sub(rule.say if log is None else _logged(rule, log), text)
    return text


def _logged(rule: Rule, log: list[Expansion]) -> Callable[[re.Match[str]], str]:
    def say(match: re.Match[str]) -> str:
        spoken = rule.say(match)
        if spoken != match[0]:
            log.append(Expansion(rule.name, match[0], spoken))
        return spoken

    return say


def ends_sentence(match: re.Match[str]) -> bool:
    """Whether the match, which swallowed a full stop, was also the end of a sentence.

    'We saw lions, tigers, etc. Then we left' needs its full stop back; 'etc. and' does not.
    """
    return _SENTENCE_END.match(match.string, match.end()) is not None


_SENTENCE_END = re.compile(r"""["”’')\]]*(?:\s+["“‘'(\[]*[^\W\d_a-zà-ÿ]|\s*$)""")
