"""Names from other languages, read by the rules of those languages with an English tongue.

English readers say 'Wojciech' wrong because they read it as English. Its own language would tell
them. The letters often give the origin away: 'szcz' is Polish and 'x' before 'i' Chinese. Where
they do not, this keeps silent.

There are tables for four traditions only. Those for German, French, Italian, Spanish, Welsh and
Japanese were written and thrown away: measured on names with known pronunciations, they did no
better than the letters of the dictionary, which is full of immigrants (``docs/pronunciation.md``).

The sounds are those that English has, because the name stands in an English sentence. Greek and
Latin names are read the way schools have always read them, 'per-SEF-uh-nee'.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

from recitara.pronunciation.sounds import Phone, Phones, parse, stressed

LAST, SECOND_LAST, THIRD_LAST = -1, -2, -3


@dataclass(frozen=True, slots=True)
class Origin:
    """How to recognise a language by its spelling, and how to read it."""

    name: str
    signs: re.Pattern[str]
    """What only this language writes, among those that appear in English books."""
    rules: tuple[tuple[re.Pattern[str], str], ...]
    stress: int

    def read(self, word: str) -> Phones | None:
        """Return the sounds of ``word``, or ``None`` if some letter has no rule."""
        sounds: list[str] = []
        at = 0
        while at < len(word):
            for pattern, sound in self.rules:
                match = pattern.match(word, at)
                if match and match.end() > at:
                    sounds.append(sound)
                    at = match.end()
                    break
            else:
                return None
        phones = parse("".join(sounds)) if any(sounds) else ()
        return _with_stress(phones, self.stress) if phones else None


def _with_stress(phones: Phones, place: int) -> Phones:
    bare = [Phone(phone.symbol) for phone in phones]
    vowels = [index for index, phone in enumerate(bare) if phone.is_vowel]
    if vowels:
        chosen = vowels[place] if -len(vowels) <= place < len(vowels) else vowels[0]
        bare[chosen] = Phone(bare[chosen].symbol, 1)
    return stressed(bare)


def _origin(name: str, signs: str, stress: int, rules: str) -> Origin:
    """Read a table: 'letters sounds, letters sounds'. Letters are a pattern, '-' is silence."""
    pairs = [pair.split() for pair in rules.split(",")]
    table = tuple((re.compile(letters), sound.strip("-")) for letters, sound in pairs)
    return Origin(name, re.compile(signs), table, stress)


_PLAIN = "b b, d d, f f, k k, l l, m m, n n, p p, r r, t t"
_ORIGINS = (
    _origin(
        "Polish",
        r"[łśźżćęąń]|sz(?![aeiou]?$)|cz(?!ar)|rz(?=[aiouy]|e(?!e))|dż|dź|ciech$|^zb|^zdz|^prz|^krz|"
        r"[aeiouy](?:wicz|wski|wska|ński|ńska)$|...[aeiouy]cki$",
        SECOND_LAST,
        "szcz ʃtʃ, sz ʃ, cz tʃ, rz ʒ, dzi(?=[aeouó]) dʒ, dz(?=i) dʒ, dz dz, dż dʒ, dź dʒ, ch x, "
        "ci(?=[aeouó]) tʃ, c(?=i) tʃ, si(?=[aeouó]) ʃ, s(?=i) ʃ, zi(?=[aeouó]) ʒ, z(?=i) ʒ, "
        "ni(?=[aeouó]) nj, i(?=[aeouó]) j, ł w, ś ʃ, ź ʒ, ż ʒ, ć tʃ, ń n, ę ɛn, ą ɒn, ó uː, "
        "w$ f, w(?=[kpstcf]) f, w v, aj aɪ, ej eɪ, oj ɔɪ, au aʊ, a ɑː, e ɛ, i$ i, i ɪ, o ɒ, u uː, "
        f"y$ i, y ɪ, c ts, g ɡ, h h, j j, s s, z z, {_PLAIN}",
    ),
    _origin(
        "Chinese",
        r"^(?:x[iu]|qi|qu(?:an)?$|zh)|(?:^|[ng])(?:xi|zh[aeiou]|qi[aou]?n?)|^cixi$",
        LAST,
        "zhi ʒɜː, chi tʃɜː, shi ʃɜː, ri rɜː, zh dʒ, ch tʃ, sh ʃ, x ʃ, q tʃ, z dz, "
        "ci(?=$|[^aeiou]) tsɜː, si(?=$|[^aeiou]) sɜː, c ts, "
        "iang jæŋ, iong jʊŋ, uang wæŋ, iao jaʊ, ian jɛn, uai waɪ, uan wɑːn, ang æŋ, eng ʌŋ, "
        "ing iːŋ, ong ʊŋ, iu joʊ, ui weɪ, uo wɔː, ue wɛ, üe wɛ, un wʊn, ai aɪ, ei eɪ, "
        "ao aʊ, ou oʊ, "
        "ia jɑː, ie jɛ, ua wɑː, an æn, en ʌn, in iːn, a ɑː, e ɜː, i iː, o ɔː, u uː, ü uː, y j, "
        f"w w, g ɡ, h h, j dʒ, s s, {_PLAIN}",
    ),
    _origin(
        "Russian",
        r"(?:[aeiouy](?:vich|vna|vsky|vskii|nsky|nskaya|vskaya|tsky|shchev|shkin|chev|zhny)$|"
        r"zh(?=[aeiou].)|shch|^kh|(?<![ckt])kh(?=[aeior])(?!a?m$)|"
        r"[^aeiou](?:nikov|nikova|nov|kov|kov[ai])$)",
        SECOND_LAST,
        "shch ʃtʃ, zh ʒ, kh k, ch tʃ, sh ʃ, ts ts, ya jɑː, yu juː, yo joʊ, ye jɛ, ky$ ki, iy$ i, "
        "ii$ i, y$ i, y i, a ɑː, e$ ə, e ɛ, ov$ ɒf, ev$ ɛf, i(?=[aeou]) i, i iː, o ɒ, u uː, "
        f"v v, g ɡ, h h, j ʒ, s s, c k, z z, w v, x ks, {_PLAIN}",
    ),
    _origin(
        "Greek",
        r"^(?:ae|pt|ps|x[aeo]|cth|rh[aeo])|(?:eus|ides|ades|iades|ocles|icles|ostratus|andros|achus|"
        r"ephone|elope|iope|ione|onoe|ocne|odice|ydice|aphne|yche|enes|anes|ates)$|"
        r"ys(?:tr|ch)|^ch(?:ae|ei|lo|lor)|^chr[aeoy]",
        THIRD_LAST,
        "^pt t, ^ps s, ^x z, ^cth θ, ^mn n, ^ct t, ae iː, oe iː, ei aɪ, eu(?=s$) iə, eu juː, au ɔː, "
        "ai aɪ, sh ʃ, ch k, ph f, th θ, rrh r, rh r, y(?=[^aeiou][aeiouy]) ɪ, y ɪ, "
        "es$ iːz, e$ i, us$ əs, "
        "os$ ɒs, is$ ɪs, as$ əs, a$ ə, on$ ən, c(?=[eiy]) s, c k, g(?=[eiy]) dʒ, g ɡ, "
        "ia iə, io aɪə, i(?=[aeou]) i, a æ, e ɛ, i ɪ, o ɒ, u juː, h h, j dʒ, q k, s(?=$) s, s s, "
        f"ss s, v v, w w, x ks, z z, cc k, ll l, mm m, nn n, pp p, rr r, tt t, {_PLAIN}",
    ),
)


def read_by_origin(word: str) -> Sequence[tuple[str, Phones]]:
    """Return what the languages that the spelling points to make of ``word``.

    ``word`` is in lower case, with its accents.
    """
    return _read(word.lower())


@lru_cache(maxsize=8192)
def _read(word: str) -> tuple[tuple[str, Phones], ...]:
    found = ((o.name, o.read(word)) for o in _ORIGINS if o.signs.search(word))
    return tuple((name, phones) for name, phones in found if phones)
