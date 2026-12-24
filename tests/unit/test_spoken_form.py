"""What a careful reader says for what is on the page."""

import random
import re
import time

import pytest

from recitara.speechtext import Expansion, Lexicon, to_spoken


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        # Numbers
        ("1,500 men and 45 horses", "one thousand five hundred men and forty-five horses"),
        ("the 1st, 22nd and 53d", "the first, twenty-second and fifty-third"),
        ("0.05 of 3.14", "zero point zero five of three point one four"),
        ("½ an hour, 2½ miles", "half an hour, two and a half miles"),
        ("3/4 of 1 1/2", "three quarters of one and a half"),
        ("a score of 5-3, pages 12–15", "a score of five three, pages twelve to fifteen"),
        ("50% at 98.6°F", "fifty per cent at ninety-eight point six degrees Fahrenheit"),
        ("221B Baker Street", "two twenty-one B Baker Street"),
        # Stammering, which is not a row of initials; its sound is told beside the text
        ("“W-w-what?” B-but n-no", "“W-w-what?” B-but n-no"),
        # Letters with full stops that make a word are kept apart
        ("C.A.T. is no cat", "C, A, T is no cat"),
        ("A. E. W. Mason wrote it", "A-E-W Mason wrote it"),
        ("“W-R-I-G-H-T,” said he, I-I-I said", "“W, R, I, G, H, T,” said he, I-I-I said"),
        ("He wrote Q.E.D. and left the U.S.A.", "He wrote QED and left the USA."),
        ("D-Day, S-shaped, a T-shirt, I-I am", "D-Day, S-shaped, a T-shirt, I-I am"),
        # Years
        ("in 1865, 1900 and 1905", "in eighteen sixty-five, nineteen hundred and nineteen oh five"),
        ("in 1066 and 2004", "in ten sixty-six and two thousand and four"),
        ("the 1860s and the '90s", "the eighteen sixties and the nineties"),
        ("the war of 1914-18", "the war of nineteen fourteen to eighteen"),
        ("1234 soldiers", "one thousand two hundred and thirty-four soldiers"),
        # Money
        ("£5 and $1.50", "five pounds and one dollar and fifty cents"),
        ("a £5 note", "a five pound note"),
        ("5s. 6d. each", "five shillings and sixpence each"),
        ("£5 10s. 6d. in all", "five pounds ten shillings and sixpence in all"),
        ("2½d. a yard, 50 gs. a year", "twopence halfpenny a yard, fifty guineas a year"),
        ("$3.5 million", "three point five million dollars"),
        # Times and dates
        ("at 3.30 P.M. sharp", "at three thirty PM sharp"),
        ("the 5.40 train", "the five forty train"),
        ("10:15, 10:05, 10:00", "ten fifteen, ten oh five, ten o'clock"),
        ("Friday, August 17th", "Friday, August seventeenth"),
        ("on 12 May 1840", "on the twelfth of May eighteen forty"),
        # Abbreviations
        ("Mr. and Mrs. Otis", "Mister and Mrs Otis"),
        ("St. James, in Baker St., London", "Saint James, in Baker Street, London"),
        ("in Baker St. He left.", "in Baker Street. He left."),
        ("the Rt. Hon. George Bell, Esq., said", "the Right Honourable George Bell, Esquire, said"),
        ("lions, etc. and tigers, &c.", "lions, et cetera and tigers, et cetera."),
        ("No. 5, vol. ii., pp. 3-4", "Number five, volume two, pages three to four"),
        ("in room no. 5, on the 5th inst.", "in room number five, on the fifth instant"),
        ("i.e. now, viz. here", "that is now, namely here"),
        ("said M. Dupin to John M. Keynes", "said Monsieur Dupin to John M Keynes"),
        # Initials
        ("E. F. Benson of the U.S.A. The end", "EF Benson of the USA. The end"),
        ("by A. Conan Doyle", "by A, Conan Doyle"),
        # Roman numerals
        ("CHAPTER IV.—THE STORM", "Chapter four. The Storm"),
        ("Henry VIII. was, Louis XIV", "Henry the Eighth was, Louis the Fourteenth"),
        ("Henry V. Stevens, not Henry V", "Henry V Stevens, not Henry the Fifth"),
        ("here Charles I. had fought", "here Charles the First had fought"),
        ("World War II", "World War two"),
        ("pp. iv–ix", "pages four to nine"),
        ("MCMXX", "nineteen twenty"),
        ("III", "Three"),
        # Blanks
        ("Mr. B——, of the ——shire regiment", "Mister B, of the blank-shire regiment"),
        ("in the year 18—, at Mr. ——'s", "in the year eighteen blank, at Mister Blank's"),
        ("“D—n it!”", "“Damn it!”"),
        # Typography
        ("his _début_ was *grand*†", "his début was grand"),
        ("wait--what? Well . . . I", "wait — what? Well… I"),
        ("“But I—”", "“But I —”"),
        ("ﬁne œuvre, Cæsar", "fine œuvre, Cæsar"),
        ("Smith & Sons, § 5", "Smith and Sons, section five"),
        ("* * *", ""),
        # Capitals
        ("THE CANTERVILLE GHOST", "The Canterville Ghost"),
        ("I said NO to him", "I said no to him"),
        ("LET US GO, I'LL SAY I AM", "Let Us Go, I'll Say I Am"),
        ("in the US, he told US", "in the US, he told us"),
        ("The BBC sent HMS Pinafore to NATO. SHH!", "The BBC sent HMS Pinafore to NATO. Shh!"),
    ],
)  # fmt: skip
def test_reads(written: str, spoken: str) -> None:
    assert to_spoken(written) == spoken


@pytest.mark.parametrize(
    "text",
    [
        "So did I. A man came. It was I. The end.",
        "For my part I, too, liked the Book I read.",
        "When Charles I loved died, I mix civil dim livid wine.",
        "He was a decent chap. I liked him.",
        "“A chap. I don't know his name.”",
        "Do not exclude me from P. I shall never be quite happy.",
        "He was a good chap. I, for one, miss him.",
        "She said No. Five of them stayed. We dined on figs and a fig. I left.",
        "The Chapter I read, the Act I saw and the Part I played.",
        "With James I, too, went Mary; to Charles I and my wife waved.",
        "In Class C they learn the letter C and sit in Section D.",
        "He said no. I went.",
        "Oh no. Five more came to tell us.",
        "I am here; am I late?",
        "He sat in the art gallery, gen up on figs, a sec before co-operating.",
        "Is it Reading or reading? Polish or polish?",
        "“Never!” cried she; “'tis (almost) done.”",
    ],
)
def test_leaves_words_that_are_already_words(text: str) -> None:
    assert to_spoken(text) == text


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("Room for 5 in. The rest waited.", "Room for five in. The rest waited."),
        ("5 in. wide, 6 ft. 2 in. tall", "five inches wide, six feet two inches tall"),
        ("I gave her the Art. 5 of us saw it.", "I gave her the Art. five of us saw it."),
        ("A pair of 5s. He won.", "A pair of fives. He won."),
        ("“M. Gardiner.”", "“M Gardiner.”"),
        ("“Why, M. Clerval, you here?”", "“Why, Monsieur Clerval, you here?”"),
        ("R. J. Tierney, P.L.G., or a J. P. I'm", "RJ Tierney, PLG, or a JP. I'm"),
        ("Whittingham And Co. Tooks Court", "Whittingham And Company. Tooks Court"),
        ("2/6 each, entry 2d, the 3d of May", "two six each, entry twopence, the third of May"),
        ("see chap. iii., vol. i. of it, p. 4", "see chapter three, volume one of it, page four"),
        ("2 October 10 p.m.", "the second of October ten PM."),
        ("“Mr. Neville St.— Oh, come!”", "“Mister Neville St. Oh, come!”"),
        ("at 62° 17′ 20″", "at sixty-two degrees seventeen minutes twenty seconds"),
    ],
)  # fmt: skip
def test_what_looks_like_an_abbreviation_needs_proof(written: str, spoken: str) -> None:
    assert to_spoken(written) == spoken


def test_a_chapter_without_a_break_is_read_in_a_moment() -> None:
    text = "And THEN I went to St. Mary's with 5 men, yes. " * 4000
    started = time.perf_counter()
    to_spoken(text)
    assert time.perf_counter() - started < 5


def test_a_lone_numeral_is_a_number_only_in_a_heading() -> None:
    assert to_spoken("I") == "I"
    assert to_spoken("I", heading=True) == "One"
    assert to_spoken("V. The Return", heading=True) == "Five. The Return"


def test_a_heading_on_its_own_line_is_followed_by_a_stop() -> None:
    assert to_spoken("CHAPTER XII\n\nTHE RETURN\n\nIt was\nlate.") == (
        "Chapter twelve. The Return. It was late."
    )


def test_what_was_said_before_is_not_expanded_again() -> None:
    once = to_spoken("Mr. B. of No. 5 St. James's owed £5 10s. in 1865, i.e. too much.")
    assert to_spoken(once) == once


def test_unknown_languages_keep_their_numbers() -> None:
    assert to_spoken("Er hat 12 _Äpfel_--sagt er.", language="de") == "Er hat 12 Äpfel — sagt er."


def test_log_explains_what_was_expanded() -> None:
    log: list[Expansion] = []
    to_spoken("Dr. No, in 1865", log=log)
    assert log == [
        Expansion("title", "Dr.", "Doctor"),
        Expansion("year", "1865", "eighteen sixty-five"),
    ]


class TestLexicon:
    lexicon = Lexicon(entries={"Otis": "Oh-tis", "St. John": "Sinjin", "Reading": "Redding"})

    def test_replaces_whole_words_only(self) -> None:
        text = "Otis's friend Otison met St. John in Reading, reading."
        assert to_spoken(text, lexicon=self.lexicon) == (
            "Oh-tis's friend Otison met Sinjin in Redding, reading."
        )

    def test_recognises_headings_in_capitals(self) -> None:
        assert to_spoken("MRS. OTIS", lexicon=self.lexicon) == "Mrs Oh-tis"

    def test_respellings_are_not_respelt(self) -> None:
        swap = Lexicon(entries={"Ann": "Bea", "Bea": "Ann"})
        assert to_spoken("Ann and Bea", lexicon=swap) == "Bea and Ann"


# Words that look like abbreviations, numerals or initials. 'his part', not 'part', because
# 'Part I' at the start of a sentence really is a number.
LOOKALIKES = """
    the ghost I a was saw house no mine street doctor civil mix dim livid ill per art fig sec am
    pm us it miss lady Otis Virginia Canterville début naïve façade o'clock don't 'tis May March
    August blood-stain up-stairs I'm I'd Saint Reading reading company county old in to at of and
    NO YES HER his_part her_book a_chapter the_scene no_letter one_page an_act
    a_chap this_fig the_sec his_art
"""
ORDINARY_WORDS = [word.replace("_", " ") for word in LOOKALIKES.split()]
MARKS = [" ", " ", " ", " ", ", ", ". ", "; ", "! ", "? ", "--", "—", " — ", "... ", "\n", "\n\n"]


def random_text(seed: int) -> str:
    """Return nonsense that is punctuated and capitalised like prose."""
    chance = random.Random(seed)
    pieces, new_sentence = [], True
    for _ in range(300):
        word, mark = chance.choice(ORDINARY_WORDS), chance.choice(MARKS)
        pieces += [word[0].upper() + word[1:] if new_sentence else word, mark]
        new_sentence = mark.strip() in (".", "!", "?") or mark == "\n\n"
    return "".join(pieces)


@pytest.mark.parametrize("seed", range(40))
def test_no_word_is_ever_lost_or_changed(seed: int) -> None:
    text = random_text(seed)
    words = re.compile(r"[^\W\d_]+")
    assert words.findall(to_spoken(text).lower()) == words.findall(text.lower())
