import { Volume2 } from "lucide-react";
import { Link } from "wouter";

import { chapterTrackId } from "@/audio/chapterTrack";
import { usePlayback } from "@/audio/playback";
import type { ChapterInfo } from "@/api/types";
import { chapterName, count, formatLength } from "@/model/format";
import { useBook } from "@/shell/BookContext";

import styles from "./ListenPage.module.css";

export function ListenChapters({
  chapters,
  current,
}: {
  chapters: ChapterInfo[];
  current: number;
}) {
  const { id } = useBook();
  const { id: playing } = usePlayback();
  const length = chapters.reduce((sum, chapter) => sum + (chapter.duration_s ?? 0), 0);
  return (
    <nav aria-label="Chapters" className={styles.chapters}>
      <h2>Chapters</h2>
      <p className={styles.soft}>{formatLength(length)} recorded</p>
      <ol>
        {chapters.map((chapter) => {
          const { warnings = 0, failed = 0 } = chapter.checks ?? {};
          return (
            <li key={chapter.index}>
              <Link
                href={`/books/${id}/listen/${chapter.index + 1}`}
                aria-current={chapter.index === current ? "page" : undefined}
              >
                <span className={styles.chapterName}>
                  {chapterName(chapter.title, chapter.index)}
                  {playing === chapterTrackId(id, chapter.index) && (
                    <Volume2 role="img" aria-label="Playing" />
                  )}
                </span>
                <span className={styles.soft}>
                  {formatLength(chapter.duration_s ?? 0)}
                  {warnings + failed > 0 && `, ${count(warnings + failed, "line")} to hear`}
                  {chapter.stale && ", changed since"}
                </span>
              </Link>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
