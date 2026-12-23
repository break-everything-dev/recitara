"""Speech tags: the "said the old housekeeper in a low voice" around a quotation.

Finding the verb works in several languages and decides whether quoted words are speech.
Finding the subject works for English and decides who speaks when no model is at hand.
"""

import re
from dataclasses import dataclass
from itertools import pairwise

from recitara.analysis.lexicon import FOREIGN_SPEECH_VERBS, SPEECH_PARTICIPLES, SPEECH_VERB
from recitara.analysis.names import PERSON_NOUNS

ANY_SPEECH_VERB = re.compile(
    rf"{SPEECH_VERB.pattern}|\b(?:{FOREIGN_SPEECH_VERBS})\b", re.IGNORECASE
)
_ANNOUNCEMENT = re.compile(
    rf"\b(?:{SPEECH_PARTICIPLES}|(?:cry|cries|shouts?|exclamation|whisper) of)$", re.IGNORECASE
)
_CLAUSE_END = re.compile(r"[.;!?]|[,:—–]\s")
_SENTENCE_END = re.compile(r"[.;!?…]")
_SENTENCE_BORDER = re.compile(r"[.!?…][\"”’'»)]*\s+(?=\W*[^\W\d_a-z])")
_ABBREVIATED = re.compile(r"\b(Mrs?|Dr|St|Ms|Rev|Hon|Capt|Col|Prof|[A-Z])\.")
_WORDS_AFTER_QUOTE = 7
_WORDS_BEFORE_QUOTE = 16

PRONOUNS = {"he", "she", "they", "i", "we"}
_PRONOUN = r"\b(?:[Hh]e|[Ss]he|[Tt]hey|I|[Ww]e)\b"
_DOT = "\u2024"
"""Stands in for the full stop of an abbreviation, which does not end a sentence."""
_SENTENCE_OPENERS = (
    r"(?:And|But|Then|So|Now|Here|There|When|As|If|It|The|An?|His|Her|Their|This|That|In|On|At|"
    r"After|Before|While|With|For|Yet|Still|Once|Suddenly|Finally|Presently|Immediately|"
    r"Slowly|Quickly|Accordingly|Instantly|Certainly|Apparently|Evidently|Fortunately|Quietly|"
    r"Softly|Gently|Again|Meanwhile|However|Indeed|What|Who|He|She|They|We|Though|Although|"
    r"Because|Since|Until|Perhaps|Never|Not|How|Why|Where|Every|Each|Some|Such|Nothing|"
    r"Something|Nobody|Somebody|Everybody|Everyone)\b"
)
_CAPITALISED = rf"(?!{_SENTENCE_OPENERS})[^\W\d_a-z](?:[\w'’]|-(?!-))*"
_PROPER = (
    rf"(?:{_CAPITALISED}{_DOT}?\s+)*?{_CAPITALISED}(?![\w{_DOT}])(?:\s+(?:{_CAPITALISED}{_DOT}(?=\s)"
    rf"|{_CAPITALISED}|(?:de|von|van|of)(?:\s+the)?\s+{_CAPITALISED}))*"
)
_DETERMINER = (
    r"(?:one\s+of\s+(?:the|his|her|their)|the|an?|his|her|their|my|our|two|three|several|both)"
)
_BELONGINGS = (
    r"(?:arms?|hands?|eyes?|face|voices?|heads?|hearts?|lips|hair|feet|back|mind|tone|words?|way|"
    r"door|room|house)\b"
)
"""Nouns that belong to a person without being one."""
_NOT_IN_A_PERSON = (
    # Words that end a noun phrase.
    r"(?:in|with|as|who|whom|which|that|to|from|at|on|and|but|by|very|rather|quite|when|while|"
    r"the|an?|his|her|their|my|our|it|he|she|they|i|we|"
    r"for|after|before|then|had|was|were|is|again|once|only|also|just|still|out|up|down|now|soon|"
    r"too|not|never|always|together|all|each|them|two|three|several|both|\w{3,}ly|\w{2,}ing|"
    rf"{_BELONGINGS})\b"
)
_PAST = (
    r"(?:came|went|took|gave|shook|rose|stood|sat|made|put|threw|held|fell|ran|let|laid|drew|felt|"
    r"saw|heard|could|would|did|might|must|should|has|have|got|kept|spoke|began|wrote|looked|"
    r"turned)\b"
)
"""Verbs that can never stand inside "the tired old man", as "tired" can."""
_VERBISH = rf"(?:{_PAST}|(?:\w{{2,}}ed|bent|left)\b)"
_ADJECTIVE = (
    r"(?:old|young|little|poor|good|great|other|same|dear|big|tall|small|first|last|next|low|weak|"
    r"deep|soft|loud|harsh|hoarse|shrill|faint|gruff|thin|pale)\b"
)
_PHRASE_WORD = rf"(?!{_NOT_IN_A_PERSON}|{_PAST}|{SPEECH_VERB.pattern})[\w'’-]+"
_NO_BELONGING = rf"(?:(?<=['’]s)|(?!\s+{_BELONGINGS}))"
"""In "a sleepy voice" nobody is named; in "the old man's voice" somebody is."""
_DESCRIBED = (
    rf"\b(?i:{_DETERMINER})\s+(?:{_PHRASE_WORD}\s+){{0,4}}?(?!{_ADJECTIVE}){_PHRASE_WORD}{_NO_BELONGING}"
    rf"(?=\s*(?:[^\w\s'’-]|$|\s(?:{_NOT_IN_A_PERSON}|{_VERBISH}|{SPEECH_VERB.pattern}|of\b)))"
    rf"(?:\s+of(?:\s+the)?\s+{_CAPITALISED})?"
)
_OWNED = (
    rf"{_PROPER}(?:(?<=['’]s)|(?<=s['’]))\s+(?:{_PHRASE_WORD}\s+){{0,2}}?"
    rf"(?:{'|'.join(sorted(PERSON_NOUNS))}|\w+(?:man|woman|maid))\b(?!['’-])"
)
"""Somebody told by whose they are: "Scrooge's nephew", who is not Scrooge.

Only with nouns that are people, as "Elizabeth's spirits rose" is about Elizabeth.
"""
_SUBJECT = rf"(?:{_PRONOUN}|{_DESCRIBED}|{_OWNED}|{_PROPER})"
_FILLER = r"(?:\s+(?:\w+ly|then|had|again|out|back|at\s+(?:last|once|length)|also|only|now))*"
_LEAD_IN = r"\W*(?:(?:and|but|then|so|here|\w+ly)\s+)*"
_VERB = rf"(?P<verb>(?i:{SPEECH_VERB.pattern}))"

_EPITHET = r"(?:(?:old|young|little|poor|good|dear)\s+)?"
_VERB_SUBJECT = re.compile(rf"(?i:{_LEAD_IN}){_VERB}{_FILLER}\s+{_EPITHET}(?P<subject>{_SUBJECT})")
_SUBJECT_VERB = re.compile(rf"(?i:{_LEAD_IN})(?P<subject>{_SUBJECT}){_FILLER}\s+{_VERB}")
_SUBJECT_ONLY = re.compile(rf"(?i:{_LEAD_IN})(?P<subject>{_SUBJECT})")
_ENDS_WITH_SUBJECT = re.compile(
    rf"(?:^|(?P<before>[\w'’-]+)?\W+)(?P<subject>{_SUBJECT}){_FILLER}\s*$"
)
_SUBORDINATE = re.compile(
    r"\W*(?:when|as|while|after|before|if|on|having|with|at|in)\b", re.IGNORECASE
)
_NOT_A_SUBJECT = {"to", "of", "at", "with", "for", "by", "from", "in", "on", "than", "like"}


@dataclass(frozen=True, slots=True)
class Tag:
    """A speech verb next to a quotation, and who it belongs to."""

    verb: str
    start: int
    end: int
    """Offsets of the clause in the text it was found in."""
    subject: str = ""
    """As written: "Mrs. Otis", "the old man", "he". Empty if it could not be told."""
    is_direct: bool = False
    """Subject and verb stand side by side, so there is little room for error."""


def tag_after(text: str) -> Tag | None:
    """The tag at the start of the narration that follows a quotation: ``said he, smiling.``"""
    lead = len(text) - len(text.lstrip(" \n\t,.-—–"))
    body = _hide_abbreviations(text[lead:])
    clause_end = _CLAUSE_END.search(body)
    clause = body[: clause_end.start()] if clause_end else body
    found = ANY_SPEECH_VERB.search(clause)
    if found is None or len(clause[: found.start()].split()) > _WORDS_AFTER_QUOTE:
        return None
    sentence_end = _SENTENCE_END.search(body)
    end = lead + (sentence_end.start() if sentence_end else len(body))
    for pattern in (_VERB_SUBJECT, _SUBJECT_VERB):
        if match := pattern.match(clause):
            subject = text[lead + match.start("subject") : lead + match.end("subject")]
            return Tag(match["verb"], lead, end, subject, is_direct=True)
    match = _SUBJECT_ONLY.match(clause)
    subject = text[lead + match.start("subject") : lead + match.end("subject")] if match else ""
    return Tag(found.group(), lead, end, subject)


def tag_before(text: str) -> Tag | None:
    """The tag that announces a quotation: ``The old man smiled, and said, ``."""
    stripped = _hide_abbreviations(text.rstrip())
    announced = stripped[-1:] in (",", ":", "—", "–", "-")
    ends = [m.end() for m in _SENTENCE_END.finditer(stripped)]
    start = ends[-1] if ends else 0
    sentence = stripped[start:]
    if announcement := _ANNOUNCEMENT.search(sentence):
        return Tag(
            announcement.group(), start, len(stripped), _first_subject(text, start, len(stripped))
        )
    found = list(ANY_SPEECH_VERB.finditer(sentence))
    if not found:
        return None
    verb = found[-1]
    distance = len(sentence[verb.end() :].split())
    if verb.group().lower() == "called" and not announced:
        return None  # usually called “The Stars and Stripes”
    if distance > (_WORDS_BEFORE_QUOTE if announced else 2):
        return None
    before = _ENDS_WITH_SUBJECT.search(sentence, 0, verb.start())
    if before and (before["before"] or "").lower() not in _NOT_A_SUBJECT:
        subject = text[start + before.start("subject") : start + before.end("subject")]
        return Tag(verb.group(), start, len(stripped), subject, is_direct=True)
    after = _VERB_SUBJECT.match(sentence, verb.start())
    if after and after["subject"].lower() not in PRONOUNS and not before:
        subject = text[start + after.start("subject") : start + after.end("subject")]
        if _first_subject(text, start, start + verb.start()) == "":
            return Tag(verb.group(), start, len(stripped), subject, is_direct=True)
    return Tag(
        verb.group(), start, len(stripped), _first_subject(text, start, start + verb.start())
    )


def subject_of(sentence: str) -> str:
    """Who a sentence is about: the first person named outside a subordinate clause."""
    return _first_subject(sentence, 0, len(sentence))


def sentences(text: str) -> list[str]:
    """Split into sentences, knowing that "Mrs." does not end one."""
    hidden = _hide_abbreviations(text)
    borders = [0, *(m.end() for m in _SENTENCE_BORDER.finditer(hidden)), len(text)]
    return [text[a:b] for a, b in pairwise(borders) if text[a:b].strip()]


def _first_subject(text: str, start: int, end: int) -> str:
    sentence = _hide_abbreviations(text[start:end])
    offset = 0
    if _SUBORDINATE.match(sentence) and "," in sentence.rstrip(" ,"):
        offset = sentence.index(",") + 1
    for match in re.finditer(_SUBJECT, sentence[offset:]):
        preceding = sentence[: offset + match.start()].split()[-1:] or [""]
        if preceding[0].lower() not in _NOT_A_SUBJECT:
            return match.group().replace(_DOT, ".")
    return ""


def _hide_abbreviations(text: str) -> str:
    """Replace the full stops of "Mr." and "B." so that they do not end a sentence."""
    return _ABBREVIATED.sub(lambda m: m.group()[:-1] + _DOT, text)
