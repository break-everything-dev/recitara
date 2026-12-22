import pytest

from recitara.tts.letters import respell_foreign_letters, to_ascii


@pytest.mark.parametrize(
    ("written", "spelt"),
    [
        ("He said ἀγάπη.", "He said agape."),
        ("Ὅμηρος sang.", "Homeros sang."),
        ("“Да,” said Наташа.", "“Da,” said Natasha."),
        ("Hélène, naïve as ever.", "Hélène, naïve as ever."),
    ],
)
def test_foreign_words_are_spelt_by_sound_in_an_english_book(written: str, spelt: str) -> None:
    assert respell_foreign_letters(written, "en") == spelt


def test_a_russian_book_keeps_its_letters() -> None:
    assert respell_foreign_letters("Наташа", "ru") == "Наташа"


def test_folding_loses_no_letter() -> None:
    assert to_ascii("Œuvre — naïve “Straße”…", "Flite") == 'Oeuvre  -  naive "Strasse"...'
