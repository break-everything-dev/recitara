"""Patterns for chapter headings, as people write them.

The window shows what a pattern finds while it is being typed, and the reader of books goes by it
later. Both ask here, so that they understand it in the same way.
"""

import re
import time

from recitara.ports import RecitaraError

_REPEATED_GROUP = re.compile(r"\)[*+{]")
_FIRST, _STEP, _LONGEST = 20, 4, 200
_SLOW_S = 0.05


class UnfinishedPatternError(RecitaraError):
    """This is no regular expression, or not yet."""


class EndlessPatternError(RecitaraError):
    """It would take hours to find out that a line does not fit."""


class HeadingPattern:
    """Tells which lines are headings."""

    def __init__(self, written: str) -> None:
        try:
            self._expression = re.compile(written)
        except (re.error, OverflowError, RecursionError) as error:
            raise UnfinishedPatternError(
                f"The chapter pattern is not a valid expression: {error}."
            ) from error
        self._risky = _REPEATED_GROUP.search(written) is not None

    def fits(self, line: str) -> bool:
        """Whether a line is a heading. Raises ``EndlessPatternError``."""
        if self._risky:
            self._try_out(line)
        return self._expression.search(line) is not None

    def _try_out(self, line: str) -> None:
        """Look at ever longer beginnings of a line before looking at all of it.

        ``^([A-Z]+ ?)+$`` seems a good way to say "all in capitals". But every letter more doubles
        the ways to divide a line, and Python tries them all if the line ends with a full stop.
        Nothing can interrupt it, and no other thread runs meanwhile. What doubles shows early.
        """
        for length in range(_FIRST, min(len(line), _LONGEST) + _STEP, _STEP):
            began = time.thread_time()
            self._expression.search(line[:length] + "\0")  # Which nothing expects at the end.
            if time.thread_time() - began > _SLOW_S:
                raise EndlessPatternError(
                    "This chapter pattern would take for ever: it repeats something that is "
                    "repeated already, like ([A-Z]+ ?)+. Write [A-Z ]+ instead."
                )
