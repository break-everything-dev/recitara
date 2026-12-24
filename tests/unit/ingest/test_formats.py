"""One behaviour per format: what is read, what is emphasis, where it came from."""

from pathlib import Path

import pytest
from books import (
    PROSE,
    of_kind,
    omitted,
    paragraphs,
    spoken,
    titles,
    write,
    zipped,
)
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from recitara.contract.projects import IngestOptions
from recitara.domain.book import Book, OmissionReason, ParagraphKind
from recitara.ingest import extract_cover, load_book
from recitara.ports import RecitaraError


def emphasised(book: Book) -> list[str]:
    return [c.slice(e.start, e.end) for c in book.chapters for e in c.emphasis]


def test_markdown(tmp_path: Path) -> None:
    text = (
        "---\ntitle: Lane\nauthor: A. Writer\n---\n\n# The Door\n\nIt was **very** *odd*,\n"
        "said [Ann](http://example.org).\n\n![plan](plan.png)\n\n---\n\n# The Stair\n\nYes.\n"
    )
    book = load_book([write(tmp_path, "b.md", text)])
    assert titles(book) == ["The Door", "The Stair"]
    assert "It was very odd, said Ann." in spoken(book)
    assert emphasised(book) == ["very", "odd"]
    assert of_kind(book, ParagraphKind.BREAK) == ["---"]
    assert "plan.png" in omitted(book, OmissionReason.ILLUSTRATION)
    assert book.metadata.author == "A. Writer"
    assert book.chapters[0].paragraphs[1].source.line == 8


def test_html(tmp_path: Path) -> None:
    text = """<!DOCTYPE html>
<html><head><title>Lane</title><style>p {}</style></head><body>
<h1>The Lane</h1>
<h2>The Door</h2>
<p>It was <i>very</i>
   odd &amp; <em>so</em>&#160;on.<span class="pagenum">12</span></p>
<pre>Come down,
come down.</pre>
<h2>The Stair</h2>
<p>Yes,<br/>she said.</p>
</body></html>"""
    book = load_book([write(tmp_path, "b.html", text)])
    assert titles(book) == ["The Door", "The Stair"]
    assert "It was very odd & so\xa0on." in spoken(book)
    assert "Yes,\nshe said." in spoken(book)
    assert of_kind(book, ParagraphKind.VERSE)[0] == "Come down,\ncome down."
    assert emphasised(book) == ["very", "so"]
    assert omitted(book, OmissionReason.PAGE_NUMBER) == "12"
    assert book.chapters[0].paragraphs[1].source.line == 5


def page(body: str) -> str:
    return f'<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"><body>{body}</body></html>'


def epub(path: Path, documents: dict[str, str], nav: dict[str, str]) -> Path:
    items = "".join(
        f'<item id="{n}" href="{n}.xhtml" media-type="application/xhtml+xml"/>' for n in documents
    )
    spine = "".join(f'<itemref idref="{n}"/>' for n in documents)
    links = "".join(f'<li><a href="{href}">{title}</a></li>' for href, title in nav.items())
    opf = (
        '<package xmlns="http://www.idpf.org/2007/opf"><metadata '
        'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Lane</dc:title>'
        "<dc:creator>A. Writer</dc:creator><dc:language>en-GB</dc:language></metadata>"
        f'<manifest>{items}<item id="nav" href="nav.xhtml" properties="nav" '
        'media-type="application/xhtml+xml"/><item id="c" href="img/c.jpg" '
        'properties="cover-image" media-type="image/jpeg"/></manifest>'
        f"<spine>{spine}</spine></package>"
    )
    members: dict[str, str | bytes] = {
        "mimetype": "application/epub+zip",
        "META-INF/container.xml": '<container><rootfiles><rootfile full-path="O/b.opf"/>'
        "</rootfiles></container>",
        "O/b.opf": opf,
        "O/nav.xhtml": page(f"<nav><ol>{links}</ol></nav>"),
        "O/img/c.jpg": b"\xff\xd8cover",
    }
    members |= {f"O/{name}.xhtml": page(body) for name, body in documents.items()}
    return zipped(path, members)


def test_epub_follows_the_spine_and_takes_titles_from_the_contents_file(tmp_path: Path) -> None:
    path = epub(
        tmp_path / "b.epub",
        {"two": f"<p>{PROSE}</p>", "one": f"<p>A <b>bold</b> start. {PROSE}</p>"},
        {"two.xhtml": "Arrival", "one.xhtml": "Departure"},
    )
    book = load_book([path])
    assert titles(book) == ["Arrival", "Departure"]
    assert (book.metadata.title, book.metadata.author, book.metadata.language) == (
        "Lane",
        "A. Writer",
        "en",
    )
    assert book.chapters[1].paragraphs[0].source.file == "b.epub!/O/one.xhtml"
    assert emphasised(book) == ["bold"]
    assert extract_cover(path) == b"\xff\xd8cover"


def test_epub_drops_gutenbergs_boilerplate(tmp_path: Path) -> None:
    body = f'<div class="pg-boilerplate">Licence words</div><p>{PROSE}</p>'
    book = load_book([epub(tmp_path / "b.epub", {"one": body}, {})])
    assert "Licence" not in spoken(book)
    assert omitted(book, OmissionReason.LICENCE_BOILERPLATE) == "Licence words"


def test_a_heading_drawn_as_a_picture_is_still_a_heading(tmp_path: Path) -> None:
    drawn = '<h2><span id="img_a.jpg">PREFACE.</span></h2>'
    body = f'{drawn}<p>{PROSE}<span id="img_b.jpg">A lamp</span></p><h2>Chapter I.</h2><p>Yes.</p>'
    book = load_book([epub(tmp_path / "b.epub", {"one": body}, {})])
    assert titles(book) == ["PREFACE.", "Chapter I."]
    assert omitted(book, OmissionReason.ILLUSTRATION) == "A lamp"


def test_docx(tmp_path: Path) -> None:
    def run(text: str, style: str = "") -> str:
        return f"<w:r><w:rPr>{style}</w:rPr><w:t xml:space='preserve'>{text}</w:t></w:r>"

    def para(runs: str, style: str = "") -> str:
        return f"<w:p><w:pPr><w:pStyle w:val='{style}'/></w:pPr>{runs}</w:p>"

    body = (
        para(run("The Door"), "Heading1")
        + para(run("It was ") + run("very", "<w:i/>") + run(" odd."))
        + para(run("The Stair"), "Heading1")
        + para(run("Yes."))
    )
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    path = zipped(
        tmp_path / "b.docx",
        {
            "word/document.xml": f"<w:document xmlns:w='{namespace}'><w:body>{body}</w:body>"
            "</w:document>"
        },
    )
    book = load_book([path])
    assert titles(book) == ["The Door", "The Stair"]
    assert paragraphs(book.chapters[0]) == ["The Door", "It was very odd."]
    assert emphasised(book) == ["very"]


def pdf(path: Path, pages: list[list[str]]) -> Path:
    writer = PdfWriter()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    fonts = DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    for lines in pages:
        sheet = writer.add_blank_page(width=600, height=800)
        sheet[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        draw = " ".join(f"({line}) Tj 0 -20 Td" for line in lines)
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 50 750 Td {draw} ET".encode())
        sheet[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(path)
    return path


def test_pdf_drops_page_furniture_and_mends_only_safe_hyphens(tmp_path: Path) -> None:
    pages = [
        ["THE LANE", "The lantern was lit and everybody in the house could see the lan-", "1"],
        ["THE LANE", "tern from the road, which was a thing they found most dis-", "2"],
        ["THE LANE", "quieting, being a well-", "known sign of trouble ahead for all.", "3"],
    ]
    book = load_book([pdf(tmp_path / "b.pdf", pages)])
    text = spoken(book)
    assert "see the lantern from the road" in text  # "lantern" occurs elsewhere
    assert "dis-quieting" in text  # "disquieting" does not, so the hyphen stays
    assert "well-known" in text
    assert "THE LANE" not in text
    assert omitted(book, OmissionReason.PAGE_NUMBER).count("THE LANE") == 3
    assert book.chapters[0].paragraphs[0].source.page == 1


def test_a_folder_of_chapters_is_read_in_natural_order(tmp_path: Path) -> None:
    for name in ("ch10.txt", "ch2.txt", "ch1.txt", "README.txt", ".hidden.txt", "cover.jpg"):
        write(tmp_path / "Lane", name, f"Text of {name}.")
    book = load_book([tmp_path / "Lane"])
    assert titles(book) == ["ch1", "ch2", "ch10"]
    assert book.metadata.title == "Lane"


def test_several_files_keep_their_order_and_their_headings(tmp_path: Path) -> None:
    second = write(tmp_path, "b.txt", f"Chapter 2\n\n{PROSE}")
    first = write(tmp_path, "a.md", f"# The Door\n\n{PROSE}")
    book = load_book([second, first])
    assert titles(book) == ["Chapter 2", "The Door"]


def test_a_zip_is_read_like_a_folder(tmp_path: Path) -> None:
    path = zipped(tmp_path / "lane.zip", {"02 Stair.txt": "Up.", "01 Door.txt": "In."})
    assert titles(load_book([path])) == ["Door", "Stair"]


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("b.mobi", b"x" * 80, "Convert it to EPUB"),
        ("b.bin", b"\x00\x01\x02", "not a format"),
        ("b.epub", b"not a zip", "damaged"),
        ("b.pdf", b"%PDF-nonsense", "could not be read"),
        ("b.txt", b"  \n", "no readable text"),
    ],
)
def test_unreadable_files_are_explained(
    tmp_path: Path, name: str, content: bytes, message: str
) -> None:
    with pytest.raises(RecitaraError, match=message):
        load_book([write(tmp_path, name, content)], options=IngestOptions())
