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

`recitara.ingest.gutenberg.search` uses Gutenberg's offline catalogue (about 20 MB), kept in
`RECITARA_HOME/catalogue` and refreshed weekly. The site's OPDS search is asked for the most
downloaded matches, which are listed first; if the catalogue cannot be fetched, the OPDS
results are used alone. `download` takes one book: plain text if available, otherwise EPUB.

Project Gutenberg's [robot policy](https://www.gutenberg.org/policy/robot_access.html) does
not allow bulk downloading from the main site. Use a
[mirror](https://www.gutenberg.org/MIRRORS.ALL) for that.
