"""One export: which files to make from which masters."""

from collections.abc import Iterator, Sequence
from itertools import accumulate
from pathlib import Path

from recitara.domain.book import BookMetadata
from recitara.domain.settings import AudioFormat, OutputSettings
from recitara.export.encode import Master, encode, join_list, probe
from recitara.export.ffmpeg import run
from recitara.export.model import FinishedChapter
from recitara.export.names import chapter_names, safe_name
from recitara.export.tags import tags_for
from recitara.ports import Progress

Outputs = dict[AudioFormat, list[Path]]
"""The audio files of each format, in reading order: one per chapter, or a single one."""


class Job:
    """The masters, the settings and a scratch folder."""

    def __init__(
        self,
        metadata: BookMetadata,
        chapters: Sequence[FinishedChapter],
        settings: OutputSettings,
        out_dir: Path,
        work: Path,
        cover: Path | None,
    ) -> None:
        self.metadata, self.chapters, self.settings = metadata, chapters, settings
        self.out_dir, self.work = out_dir, work
        self.masters: list[Master] = [probe(chapter.master) for chapter in chapters]
        self.cover = _usable_cover(cover, work) if cover else None

    def _split_into_chapters(self, format_: AudioFormat) -> bool:
        return self.settings.one_file_per_chapter and format_ is not AudioFormat.M4B

    def run(self, progress: Progress) -> Outputs:
        """Encode every requested format."""
        formats = list(dict.fromkeys(self.settings.formats))
        counts = [len(self.chapters) if self._split_into_chapters(f) else 1 for f in formats]
        done, outputs = 0, Outputs()
        progress.update("export", done, sum(counts))
        for format_ in formats:
            split = self._split_into_chapters(format_)
            made = self._each(format_) if split else self._whole(format_)
            files = outputs[format_] = []
            for path in made:
                files.append(path)
                done += 1
                progress.update("export", done, sum(counts), path.name)
        return outputs

    def _each(self, format_: AudioFormat) -> Iterator[Path]:
        names = chapter_names([chapter.title for chapter in self.chapters])
        rows = zip(self.chapters, self.masters, names, strict=True)
        for number, (chapter, master, name) in enumerate(rows, 1):
            track = f"{number}/{len(self.chapters)}"
            yield encode(
                ["-i", str(master.path)],
                self.out_dir / f"{name}.{format_}",
                format_,
                self.settings,
                channels=master.channels,
                tags=tags_for(self.metadata, format_, chapter.title, track),
                cover=self.cover,
                work=self.work,
            )

    def _whole(self, format_: AudioFormat) -> Iterator[Path]:
        listing = join_list(self.masters, self.work)
        ends = list(accumulate(master.duration_s for master in self.masters))
        marks = [
            (chapter.title, end - master.duration_s, end)
            for chapter, master, end in zip(self.chapters, self.masters, ends, strict=True)
        ]
        yield encode(
            ["-f", "concat", "-safe", "0", "-i", str(listing)],
            self.out_dir / f"{safe_name(self.metadata.title)}.{format_}",
            format_,
            self.settings,
            channels=max(master.channels for master in self.masters),
            tags=tags_for(self.metadata, format_, self.metadata.title),
            marks=marks,
            cover=self.cover,
            work=self.work,
        )


def _usable_cover(cover: Path, work: Path) -> Path:
    """Players understand JPEG and PNG; convert anything else."""
    with cover.open("rb") as file:
        head = file.read(8)
    if head.startswith((b"\xff\xd8\xff", b"\x89PNG")):
        return cover
    converted = work / "cover.jpg"
    run(["-i", str(cover), "-frames:v", "1", "-pix_fmt", "yuvj420p", str(converted)])
    return converted
