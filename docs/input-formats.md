# Input formats

`recitara.ingest.load_book(paths)` accepts one file, several files (one per chapter, in the
order given), a folder or a zip of chapter files.

| Format | Notes |
|---|---|
| Text (`.txt`) | UTF-8, UTF-16 or Windows-1252, with or without a byte-order mark. |
| Markdown (`.md`) | `#` and underlined headings, emphasis, thematic breaks, `---` front matter. |
| HTML, XHTML | Headings `h1`–`h6`, `i`/`em`/`b`/`strong` as emphasis, `pre` as verse. |
| EPUB | Spine order; titles from the navigation file or NCX; metadata and cover. DRM is refused. |
| Word (`.docx`) | Heading styles, italic and bold, footnotes, title and author. |
| PDF | Needs a text layer (run OCR on scans first). Headers, footers and page numbers are removed. |
| MOBI, AZW | Not read. Convert to EPUB first, for example with Calibre's `ebook-convert`. |

In folders and zips, files are sorted naturally (`chapter2` before `chapter10`). Hidden
files and pictures are ignored. Anything else that is not read (an unsupported type, a
`README` or `LICENSE`, an empty file) is listed in the omissions and in `Book.warnings`.

## What happens to the text

Nothing about the characters changes: no quote straightening, spelling or dash changes.

- Hard-wrapped lines are joined with a space. Where the margin split `word--` or
  `well-` from the next word, they are joined without one.
- Verse and letters keep their line breaks.
- Paragraphs are separated by one blank line. Scene breaks such as `* * *` are kept.
- `_italics_`, `=bold=` and markup emphasis become emphasis spans; the markers are removed.
- In PDFs a hyphen at a line end is removed only if the book writes the joined word
  elsewhere. Otherwise it stays.

Whatever is not read is listed in the book's omissions with a reason: licence text,
contents and picture lists, illustration captions, page numbers, footnotes (a closing
"Footnotes" section too), transcriber's notes, title pages, the printer's imprint after the
last words and skipped files. `IngestOptions.read_footnotes` and `read_captions` keep
footnotes and captions in the reading. An author the file does not name is taken from the
"by" line of the title page.

## Chapters

A pattern (`IngestOptions.chapter_pattern`) decides alone; if nothing matches it, that is an
error. In plain text every line is held against it, elsewhere the first line of each paragraph.
`contract/patterns.py` does it, for the window's preview as well, and refuses a pattern that would
take for ever. Otherwise:

1. Headings such as `CHAPTER IV`, `Stave One`, `Letter 2` or `FIRST ACT` are all taken,
   however the table of contents words them. `BOOK` and `PART` lines join the chapter after.
2. Without those, the table of contents and bare numbers that count up (`I`, `II`), which
   may start again in each part, complete each other.
3. Then `BOOK` headings, the EPUB navigation file, markup headings and short lines in
   capitals, in that order.

Contents lists are recognised with or without a "Contents" line, and are not read. Prefaces,
introductions, prologues, epilogues and the like are chapters too. A book with no
detectable chapters is one chapter. With several files, each file is a chapter.

Detection is a judgement. Where it looks doubtful (numbering that jumps, contents entries
with no chapter, one chapter far longer or shorter than the rest), `Book.warnings` says so
in plain sentences. Look at the chapter list before rendering, and use a pattern if it is
wrong.

## Project Gutenberg

`recitara.ingest.gutenberg.search` looks through Gutenberg's own catalogue on this computer. The
file, `pg_catalog.csv.gz` (5.6 MB), is fetched from www.gutenberg.org for the first search, kept in
`catalogue` in the data folder, and renewed by the first search after a week. What somebody searches
for is sent nowhere. `download` fetches one book: plain text if there is any, otherwise EPUB.

The catalogue does not say how much a book is read. Books are therefore ranked by what goes with it:
shelves they were put on by hand, the number of editions, an early number. Compared with the order by
downloads on Gutenberg's website, for ten titles and names in December 2026, 96 % of the five most
read matches were among the first twenty; without these signs it was 80 %.

### What Gutenberg asks of programs, and how we keep to it

As read in December 2026 in their [rules for robots](https://www.gutenberg.org/policy/robot_access.html),
[terms of use](https://www.gutenberg.org/policy/terms_of_use.html),
[catalogues and feeds](https://www.gutenberg.org/ebooks/offline_catalogs.html) and `robots.txt`:

| They ask | We |
|---|---|
| The website is for people. Automated tools are blocked | fetch a book only when a person asks for that one. There is no command for several, and nothing is fetched ahead |
| Many books, more than about 100 a day, come from a [mirror](https://www.gutenberg.org/MIRRORS.ALL) | leave that to other programs |
| Programs that search use the catalogue file, which is new once a week | do, and ask for it once a week at most |
| `robots.txt` closes `/ebooks/search` to programs. The OPDS feed is under that address and will end in 2027 | do not use either |
| Programs say who they are, with an address to complain to | send `recitara/VERSION (+https://github.com/break-everything-dev/recitara)` with every request |
| Links lead to the page of a book, not to its files | keep and show `https://www.gutenberg.org/ebooks/NUMBER` |

`internet.USER_AGENT` is that name, and `tests/unit/ingest/test_gutenberg.py` keeps watch over it and
over the addresses.
