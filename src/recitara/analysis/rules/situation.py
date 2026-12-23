"""What a reader keeps in mind while a chapter goes on: who is there and who just spoke.

This is what turns "he", "his wife" or nothing at all into a person.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from recitara.analysis.names import SPOUSE_TITLE, parse_name, with_surname_of
from recitara.analysis.rules.directory import Directory, Person
from recitara.analysis.segmentation import Piece, narration_only
from recitara.analysis.tags import sentences
from recitara.domain.book import Chapter
from recitara.domain.voice import Gender

_MEMORY = 8
"""Turns of a conversation that are remembered when nobody is named."""
LARGEST_GAP = 3
"""Paragraphs after which a conversation counts as over."""
_REACH = 6
"""Paragraphs to search backwards for the person behind "he"."""
_LONGEST_TAG = 8
"""Words of narration after a line that still belong to it; more is a story of its own."""
_ENTRANCE_REACH = 2500
"""Characters within which "the boy" can still be the one who came in as "a boy"."""
_NO_ENTRANCE = {
    *("was", "is", "were", "be", "been", "being", "became", "become", "like", "as", "such", "than"),
    *("only", "but", "not", "quite", "still", "just", "half", "for", "of", "seemed", "looked"),
}
"""Words before "a boy" that say what somebody is like and bring in nobody."""
GENDER_OF = {"he": Gender.MALE, "she": Gender.FEMALE}
_BEFORE_ADDRESS = re.compile(
    r"(?:^|[,.!?;“\"‘'—-])\s*(?:(?:my|dear|dearest|poor|oh|little|ah|well|good)\s+)*$",
    re.IGNORECASE,
)
_AFTER_ADDRESS = re.compile(r"\s*(?:$|[,.!?;”\"’'—-])")


@dataclass(frozen=True, slots=True)
class Turn:
    """What somebody said in one paragraph."""

    paragraph: int
    speaker: str
    text: str


class Situation:
    """The state of affairs in one chapter, updated turn by turn."""

    def __init__(self, directory: Directory, chapter: Chapter, pieces: Sequence[Piece]) -> None:
        self._directory = directory
        self._chapter = chapter
        self._narration = narration_only(chapter, pieces)
        self._positions = {p.index: n for n, p in enumerate(chapter.paragraphs)}
        self.turns: list[Turn] = []

    def talking(self, paragraph: int) -> list[Person]:
        """Who has been talking, latest first, as long as the conversation has not lapsed."""
        found: list[Person] = []
        latest = paragraph
        for turn in reversed(self.turns[-_MEMORY:]):
            if latest - turn.paragraph > LARGEST_GAP:
                break
            latest = turn.paragraph
            person = self._directory.get(turn.speaker)
            if person is not None and person not in found:
                found.append(person)
        return found

    def addressed(self, speech: str) -> set[str]:
        """People the line speaks to: "Well, Cecil, if you won't go back"."""
        found: set[str] = set()
        for start, end, person in self._directory.mentions(speech):
            lead = _BEFORE_ADDRESS.search(speech[:start])
            follow = _AFTER_ADDRESS.match(speech[end:])
            # A line that is nothing but a name and a full stop answers "Who?".
            is_answer = not speech[:start].strip("“”\"‘’' ") and speech[end:].startswith(".")
            if lead and follow and not is_answer:
                found.add(person.id)
        return found

    def behind_pronoun(
        self, pronoun: str, offset: int, paragraph: int, speech: str
    ) -> Person | None:
        """The person "he" or "she" at ``offset`` most likely stands for.

        Nearest first: whoever the paragraph names, whoever the narrator just told about,
        the other one in the conversation, and at last anybody named not long ago.
        """
        wanted = GENDER_OF.get(pronoun)
        if wanted is None:  # they, we
            groups = (p for p in self._named_before(offset, paragraph) if p.is_group)
            return next(groups, None)
        addressed = self.addressed(speech)

        def fitting(people: Sequence[Person]) -> list[Person]:
            return [
                p
                for p in people
                if not p.is_group and p.id not in addressed and p.gender in (wanted, None)
            ]

        talking = self.talking(paragraph)
        last, others = fitting(talking[:1]), fitting(talking[1:])
        story = self._story_since(paragraph)
        nearest = [
            *fitting(self._named_before(offset, paragraph, reach=0)),
            *((*fitting(self._named_in(story)), *last) if story else ()),
            *others,
            *last,
            *fitting(self._named_before(offset, paragraph)),
        ]
        known = (p for p in nearest if p.gender is wanted)
        return next(known, None) or next(iter((*others, *last, *nearest)), None)

    def relative(self, subject: str, offset: int, paragraph: int, speech: str) -> Person | None:
        """Read "his wife" as Mrs. Bennet when Mr. Bennet, or their daughter, is around."""
        determiner, *_ = subject.lower().split()
        title = SPOUSE_TITLE.get(parse_name(subject).noun)
        if title is None or determiner not in ("his", "her", "their", "my"):
            return None
        addressed = (self._directory.get(person_id) for person_id in self.addressed(speech))
        around = [
            *(person for person in addressed if person is not None),
            *self.talking(paragraph),
            *self._named_before(offset, paragraph),
        ]
        for person in around:
            for name in person.names:
                spouse = self._directory.find(with_surname_of(title, name))
                if spouse is not None and spouse is not person:
                    return spouse
        return None

    def is_newcomer(self, noun: str, offset: int) -> bool:
        """Whether "the boy" at ``offset`` is one who came in as "a boy" not long ago.

        "There was a boy" enters somebody; "Tom was a boy" and "like a boy" do not.
        """
        entrance = re.compile(
            rf"(?P<before>[\w'’-]*,?)\s+(?i:an?|another)\s+(?:[\w'’-]+\s+){{0,3}}?{re.escape(noun)}\b"
            r"(?!['’]|\s+(?:named|called)\b)"
        )
        told = self._narration[max(0, offset - _ENTRANCE_REACH) : offset]
        return any(
            m["before"].lower() not in _NO_ENTRANCE and not m["before"].endswith(",")
            for m in entrance.finditer(told)
        )

    def _named_before(self, offset: int, paragraph: int, *, reach: int = _REACH) -> list[Person]:
        """People the narrator named before ``offset``, as in ``_named_in``."""
        first = max(0, self._positions[paragraph] - reach)
        return self._named_in(self._narration[self._chapter.paragraphs[first].start : offset])

    def _named_in(self, text: str) -> list[Person]:
        """People in ``text``, nearest sentence first, its subject before others."""
        found: dict[str, Person] = {}
        for sentence in reversed(sentences(text)):
            for _, _, person in self._directory.mentions(sentence):
                found.setdefault(person.id, person)
        return list(found.values())

    def _story_since(self, paragraph: int) -> str:
        """What the narrator told between the last line and this paragraph, if more than a tag."""
        position = self._positions[paragraph]
        if position == 0:
            return ""
        before = self._chapter.paragraphs[position - 1]
        told = self._narration[before.start : before.end].rstrip()
        # Speech is blanked out, so the last gap ends where the last line did.
        spoken_until = max((m.end() for m in re.finditer(r"\s{2,}", told)), default=0)
        tail = told[spoken_until:]
        return tail if len(tail.split()) > _LONGEST_TAG else ""
