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
files, `README`, `LICENSE` and unsupported types are ignored.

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
contents and picture lists, illustration captions, page numbers, footnotes, transcriber's
notes and title pages. `IngestOptions.read_footnotes` and `read_captions` keep the last two
kinds of note in the reading.

## Chapters

The first of these that applies decides:

1. `IngestOptions.chapter_pattern`, a regular expression matched against the first line of
   each paragraph.
2. The book's own table of contents.
3. Headings such as `CHAPTER IV`, `Stave One`, `Letter 2`, `BOOK III`.
4. Bare numbers that count up without starting again (`I`, `II` or `1`, `2`).
5. The EPUB navigation file, then markup headings.
6. Short lines in capitals with space above them, or other numbering.

Prefaces, introductions, prologues, epilogues and the like are chapters too. A book with no
detectable chapters is one chapter. With several files, each file is a chapter.

Detection is a judgement. It has been checked against a handful of Project Gutenberg books;
look at the chapter list before rendering, and use a pattern if it is wrong.

## Project Gutenberg

`recitara.ingest.gutenberg.search` uses Gutenberg's offline catalogue (about 20 MB), kept in
`RECITARA_HOME/catalogue` and refreshed weekly; if it cannot be fetched, the site's OPDS
search is used. `download` takes one book: plain text if available, otherwise EPUB.

Project Gutenberg's [robot policy](https://www.gutenberg.org/policy/robot_access.html) does
not allow bulk downloading from the main site. Use a
[mirror](https://www.gutenberg.org/MIRRORS.ALL) for that.
