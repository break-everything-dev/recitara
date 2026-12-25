# Output formats

`recitara.export.export_book` encodes the mastered chapters with the `ffmpeg` program.

| Format | Files | Codec | Cover | Sample rates |
|---|---|---|---|---|
| `mp3` | per chapter or one | MP3, constant bit rate, ID3v2.3 | yes | up to 48 kHz |
| `m4b` | always one, with chapter marks | AAC | yes | up to 48 kHz |
| `m4a` | per chapter or one | AAC | yes | up to 48 kHz |
| `opus` | per chapter or one | Opus | yes | 16, 24 or 48 kHz |
| `flac` | per chapter or one | lossless, 16 or 24 bit | yes | up to 192 kHz |
| `wav` | per chapter or one | PCM, 16 or 24 bit | no | up to 192 kHz |

A sample rate that a lossy codec cannot carry is lowered to the nearest one it can.
Reducing to 16 bit uses triangular dither. `output.bitrate_kbps` applies to lossy formats.

With `output.one_file_per_chapter`, which is on unless you change it, the files are named `01 - Chapter title.mp3`, safe on Windows,
macOS and Linux. Otherwise, and for M4B, the one file is named after the book.
`recitara settings BOOK output` shows and changes all of this; see [cli.md](cli.md).

## Tags

Title, album (the book), artist and album artist (the author), composer (`Recitara`, as
narrator), genre `Audiobook`, year, track number, and the source web address as a comment, unless
`output.name_source` is off.
Series go in `SERIES` and `SERIES-PART`, or in the grouping field for MP4. M4B files are
marked as audiobooks. Tags never contain paths from your computer.

## Files beside the audio

- `audiobook.json`: book details and, per chapter, its duration, its file in each format and
  where it starts within that file (`start_s`). Only file names are recorded.
- `playlist.m3u8` for chapter-per-file output (one per format if there are several).
- `credits.txt`: the book, the engines whose voices were recorded, whoever has to be named for them,
  and the sounds.
