"""Where narration ends and speech begins, in all the ways books do it."""

import random

import pytest
from analysis_books import book_of, chapter_of

from recitara.analysis.quotes import Marks, QuoteStyle
from recitara.analysis.segmentation import Piece, split_chapter, style_of, to_segments
from recitara.domain.book import Chapter
from recitara.domain.script import ChapterScript, SegmentKind, verify_coverage

DOUBLE = QuoteStyle(Marks.DOUBLE)
SINGLE = QuoteStyle(Marks.SINGLE)
MARK = {
    SegmentKind.NARRATION: "N",
    SegmentKind.DIALOGUE: "D",
    SegmentKind.THOUGHT: "T",
    SegmentKind.HEADING: "H",
}


def check(chapter: Chapter, style: QuoteStyle) -> list[Piece]:
    pieces = split_chapter(chapter, style)
    script = ChapterScript(chapter=chapter.index, segments=to_segments(chapter, pieces))
    verify_coverage(chapter, script)
    return pieces


def split(text: str, style: QuoteStyle | None = None) -> list[str]:
    """``["D:“Yes,”", "N:said she."]``; the style is detected unless given."""
    book = book_of(text)
    pieces = check(book.chapters[0], style or style_of(book))
    return [f"{MARK[p.kind]}:{book.chapters[0].text[p.start : p.end]}" for p in pieces]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("“Yes,” said she.", ["D:“Yes,”", "N:said she."]),
        ('"Yes," said she.', ['D:"Yes,"', "N:said she."]),
        (
            '"I think," said she, "that it rains." He nodded.',
            ['D:"I think,"', "N:said she,", 'D:"that it rains."', "N:He nodded."],
        ),
        (
            '"I am not at all sure," he turned to the window, "that we should."',
            [
                'D:"I am not at all sure,"',
                "N:he turned to the window,",
                'D:"that we should."',
            ],
        ),
        ("“Yes”, said she.", ["D:“Yes”,", "N:said she."]),
        ('"at him,"--a very just remark.', ['D:"at him,"--', "N:a very just remark."]),
        ("He said—“Come!”—and left.", ["N:He said—", "D:“Come!”—", "N:and left."]),
        ("“He said ‘never,’” said I.", ["D:“He said ‘never,’”", "N:said I."]),
        ("“He said “never” to me,” she cried.", ["D:“He said “never” to me,”", "N:she cried."]),
        ("“Stop!” “Why?”", ["D:“Stop!”", "D:“Why?”"]),
        ("(“Hush,” she said.)", ["D:(“Hush,”", "N:she said.)"]),
        ("“…!”", ["N:“…!”"]),
        ("# “Speech” in a heading", ["H:“Speech” in a heading"]),
    ],
)  # fmt: skip
def test_double_quotes(text: str, expected: list[str]) -> None:
    assert split(text, DOUBLE) == expected


@pytest.mark.parametrize(
    "text",
    [
        "The twins, usually called “The Stars and Stripes,” as they were always waving.",
        "His last appearance as “Red Reuben, or the Strangled Babe,” had been a success.",
        "They sailed in the “Hesperus” at dawn.",
        "It was an extremely difficult “make-up,” if I may use the expression.",
        "“Red Reuben” was his finest part.",
        "He never said anything again but “Double Sixes.”",
        "Over the door was the motto “Dum spiro spero” in gold.",
        "The so-called “experts” disagreed.",
    ],
)
def test_quoted_words_that_nobody_says_stay_with_the_narrator(text: str) -> None:
    assert split(text, DOUBLE) == [f"N:{text}"]


@pytest.mark.parametrize(
    ("text", "speech"),
    [
        ("Two figures leaped out and shrieked “BOO!” in his ear.", "D:“BOO!”"),
        ("He answered “No” and went on.", "D:“No”"),
        ("The Queen went on shouting “Off with his head!” to all.", "D:“Off with his head!”"),
        ("She smiled in a quaint, old-fashioned manner. “Welcome.”", "D:“Welcome.”"),
        ("“What a fool I was,” he thought.", "T:“What a fool I was,”"),
    ],
)  # fmt: skip
def test_short_speech_is_recognised_by_its_surroundings(text: str, speech: str) -> None:
    assert speech in split(text, DOUBLE)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "‘I don’t know,’ said he. ‘The boys’ room is cold, and ’tis late.’",
            ["D:‘I don’t know,’", "N:said he.", "D:‘The boys’ room is cold, and ’tis late.’"],
        ),
        (
            "'I don't know,' said he. 'The boys' room is cold, and 'tis late.'",
            ["D:'I don't know,'", "N:said he.", "D:'The boys' room is cold, and 'tis late.'"],
        ),
        (
            "'He called me \"sir,\" and bowed,' she said.",
            ["D:'He called me \"sir,\" and bowed,'", "N:she said."],
        ),
        ("'Tis pity, for the ladies' sake.", ["N:'Tis pity, for the ladies' sake."]),
        ("The dogs' barking woke 'em.", ["N:The dogs' barking woke 'em."]),
        ("‘Goin’ home?’ he asked.", ["D:‘Goin’ home?’", "N:he asked."]),
        ("‘Fish’, he said, ‘is good.’", ["D:‘Fish’,", "N:he said,", "D:‘is good.’"]),
        ("It was in the '45, so they say.", ["N:It was in the '45, so they say."]),
    ],
)  # fmt: skip
def test_british_single_quotes_among_apostrophes(text: str, expected: list[str]) -> None:
    assert split(text, SINGLE) == expected


def test_a_speech_of_several_paragraphs_stays_one_speech() -> None:
    chapter = chapter_of("“First.\n\n“Second.\n\n“Third,” he said.\n\n“New.”")
    pieces = check(chapter, DOUBLE)
    assert [p.continues for p in pieces if p.is_spoken] == [False, True, True, False]


def test_verse_recited_inside_a_speech_belongs_to_the_speaker() -> None:
    text = '"There are only six lines:\n\n> "\'When a girl can win\n> Prayer,\'\n\n"That is all."'
    pieces = check(chapter_of(text), DOUBLE)
    assert [(p.kind, p.continues) for p in pieces] == [
        (SegmentKind.DIALOGUE, False),
        (SegmentKind.DIALOGUE, True),
        (SegmentKind.DIALOGUE, True),
    ]


def test_a_letter_read_aloud_runs_on_until_its_closing_mark() -> None:
    text = "“It says this:\n\n> Dear Sir,\n> come at once.\n\nYours, etc.” He folded it."
    assert split(text, DOUBLE)[-2:] == ["D:Yours, etc.”", "N:He folded it."]


@pytest.mark.parametrize("mark", ['"', "“”"])
def test_a_forgotten_closing_mark_does_not_flip_what_follows(mark: str) -> None:
    left, right = mark[0], mark[-1]
    text = (
        f"{left}I have lost it, said he.\n\nHe went out into the rain.\n\n"
        f"{left}Come back,{right} she cried."
    )
    assert split(text, DOUBLE) == [
        f"D:{left}I have lost it,",
        "N:said he.",
        "N:He went out into the rain.",
        f"D:{left}Come back,{right}",
        "N:she cried.",
    ]


def test_a_forgotten_opening_mark_is_inferred() -> None:
    assert split('Hello," said he.\n\nHe sat.', DOUBLE) == ['D:Hello,"', "N:said he.", "N:He sat."]


def test_a_mark_with_a_stray_space_still_opens() -> None:
    assert split('He said," Come here." Then he left.', DOUBLE) == [
        "N:He said,",
        'D:" Come here."',
        "N:Then he left.",
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "„Ja“, sagte er. „Komm!“\n\n„Nein.“",
            ["D:„Ja“,", "N:sagte er.", "D:„Komm!“", "D:„Nein.“"],
        ),
        ("»Ja«, sagte er. »Komm!«", ["D:»Ja«,", "N:sagte er.", "D:»Komm!«"]),
        ("« Oui », dit-il. « Viens ! »", ["D:« Oui »,", "N:dit-il.", "D:« Viens ! »"]),
        ("”Ja”, sade han. ”Kom!”", ["D:”Ja”,", "N:sade han.", "D:”Kom!”"]),
        (
            "—No sé —dijo él—. Quizá.\n\n—¿Por qué?\n\nElla calló.",
            ["D:—No sé", "N:—dijo él—.", "D:Quizá.", "D:—¿Por qué?", "N:Ella calló."],
        ),
        (
            "— Bonjour, dit Pierre, entrez.\n\n— Merci, répondit-elle.\n\nIl pleuvait.",
            [
                "D:— Bonjour,",
                "N:dit Pierre,",
                "D:entrez.",
                "D:— Merci,",
                "N:répondit-elle.",
                "N:Il pleuvait.",
            ],
        ),
        (
            "—I was there, said Stephen.\n\n—And you left?\n\n—I left—at once.",
            ["D:—I was there,", "N:said Stephen.", "D:—And you left?", "D:—I left—at once."],
        ),
        (
            "—It is late, he said.\n\n—So it is! Stephen answered. Come.",
            ["D:—It is late,", "N:he said.", "D:—So it is!", "N:Stephen answered.", "D:Come."],
        ),
        (
            "— Не знаю, — сказал он. — Может быть.\n\n— Да.",
            ["D:— Не знаю,", "N:— сказал он. —", "D:Может быть.", "D:— Да."],
        ),
    ],
)
def test_other_typographic_traditions(text: str, expected: list[str]) -> None:
    assert split(text) == expected


@pytest.mark.parametrize(
    ("text", "marks"),
    [
        ("“Don’t,” he said. “It’s ‘verboten,’ boys’ rules.”\n\n“Oh.”", Marks.DOUBLE),
        ("‘Don’t,’ he said. ‘She said “never,” you know.’\n\n‘Oh.’", Marks.SINGLE),
        ("The dogs' tails wagged. Don't ask why; 'tis only nature.", Marks.DOUBLE),
        ("Nothing at all.", Marks.DOUBLE),
        ("« Oui. » Il lut le mot “fin” sur la porte.", Marks.GUILLEMETS),
    ],
)
def test_the_quote_style_is_found_by_evidence(text: str, marks: Marks) -> None:
    assert style_of(book_of(text)).marks is marks


def test_dashes_in_a_book_with_quotes_are_just_dashes() -> None:
    style = style_of(book_of("“Yes.”\n\n“No.”\n\n“Oh.”\n\n—Shakespeare\n\n—Milton"))
    assert not style.dashes


def test_segment_ids_are_stable_and_unique() -> None:
    chapter = chapter_of("“Yes,” said she.\n\n* * *\n\nThree.", index=4)
    segments = to_segments(chapter, split_chapter(chapter, DOUBLE))
    assert [s.id for s in segments] == ["c4-p0-s0", "c4-p0-s1", "c4-p2-s0"]


def test_nothing_is_ever_lost_however_nasty_the_punctuation() -> None:
    marks = ['"', "“", "”", "„", "'", "‘", "’", "«", "»", "—", "--", "-", "…", "...", "`", "´"]
    glue = [" ", " ", " ", "", "\n", "\u00a0", ", ", ". ", "! ", "? ", ": ", "; ", "(", ")", "["]
    words = [
        "said",
        "he",
        "I",
        "don",
        "t",
        "boys",
        "dijo",
        "cried",
        "Mrs",
        "5",
        "é",
        "日本",
        "’tis",
    ]
    alphabet = marks + glue + words + ["\n\n", "\n\n* * *\n\n", "\n\n# Heading\n\n", "\n\n> "]
    styles = [QuoteStyle(m, dashes=d) for m in Marks for d in (False, True)]
    rng = random.Random(1887)
    for _ in range(4000):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 60)))
        if not text.strip():
            continue
        book = book_of(text)
        for style in (style_of(book), rng.choice(styles)):
            pieces = check(book.chapters[0], style)
            for piece in pieces:
                inside = book.chapters[0].text[piece.start : piece.end]
                assert inside == inside.strip()
