"""One spelling for words that are written two ways, so that two texts can be compared."""

import re

_PAIRS = {
    "ageing": "aging",
    "axe": "ax",
    "cheque": "check",
    "cheques": "checks",
    "connexion": "connection",
    "cosy": "cozy",
    "defence": "defense",
    "draught": "draft",
    "draughts": "drafts",
    "enquire": "inquire",
    "enquired": "inquired",
    "enquiry": "inquiry",
    "enquiries": "inquiries",
    "fulfil": "fulfill",
    "gaol": "jail",
    "gaoler": "jailer",
    "grey": "gray",
    "greyish": "grayish",
    "jewellery": "jewelry",
    "judgement": "judgment",
    "licence": "license",
    "mould": "mold",
    "mouldy": "moldy",
    "mouldering": "moldering",
    "moustache": "mustache",
    "moustaches": "mustaches",
    "offence": "offense",
    "okay": "ok",
    "plough": "plow",
    "ploughed": "plowed",
    "practise": "practice",
    "practised": "practiced",
    "practising": "practicing",
    "pretence": "pretense",
    "programme": "program",
    "programmes": "programs",
    "pyjamas": "pajamas",
    "sceptic": "skeptic",
    "sceptical": "skeptical",
    "scepticism": "skepticism",
    "shew": "show",
    "shewed": "showed",
    "shewn": "shown",
    "skilful": "skillful",
    "skilfully": "skillfully",
    "smoulder": "smolder",
    "smouldering": "smoldering",
    "tyre": "tire",
    "tyres": "tires",
    "waggon": "wagon",
    "waggons": "wagons",
    "wilful": "willful",
    "wilfully": "willfully",
    "woollen": "woolen",
}
_OUR = re.compile(
    r"^(ard|arm|arb|behavi|cand|clam|col|demean|discol|dishon|disfav|enam|endeav|fav|ferv|flav|"
    r"harb|hon|hum|lab|misdemean|neighb|od|parl|ranc|rig|rum|savi|sav|splend|succ|tum|val|vap|vig)"
    r"our"
)
_RE = re.compile(
    r"^(calib|cent|fib|lit|lust|manoeuv|meag|met|kilomet|centimet|och|sab|scept|somb|spect|theat)"
    r"re(s?)$"
)
_DOUBLED = re.compile(
    r"^((?:un)?(?:cancel|channel|counsel|duel|equal|funnel|gambol|grovel|jewel|label|level|"
    r"libel|marvel|model|pencil|quarrel|ravel|revel|rival|shovel|signal|snivel|swivel|travel|"
    r"tunnel))l(ed|ing|er|ers|or|ors|ous|ously)$"
)
_ISE = re.compile(r"^(\w{2,}[^aeiou])is(e|ed|es|er|ers|ing|ation|ations)$")
# Never written with a z, in America either.
_ISE_ANYWAY = re.compile(
    r"^(?:un|dis|re)?(?:adv|advert|ar|chast|circumc|clockw|compr|comprom|conc|dem|desp|dev|"
    r"enterpr|exc|exerc|expert|franch|improv|inc|likew|merchand|mort|otherw|parad|prem|prom|rev|"
    r"superv|surpr|telev|treat|w)is"
)
_YSE = re.compile(r"^((?:para|ana|cata)l)ys(e|ed|es|er|ers|ing)$")


def comparable(word: str) -> list[str]:
    """Return ``word``, lower case and without apostrophes, in its American spelling."""
    if word in _PAIRS:
        return [_PAIRS[word]]
    word = _OUR.sub(r"\1or", word)
    word = _RE.sub(r"\1er\2", word)
    word = _DOUBLED.sub(r"\1\2", word)
    word = _YSE.sub(r"\1yz\2", word)
    if not _ISE_ANYWAY.match(word):
        word = _ISE.sub(r"\1iz\2", word)
    return [word]
