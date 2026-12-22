import { at } from "@/api/client";
import type { ChapterInfo } from "@/api/types";
import { chapterName } from "@/model/format";

import { playback, type Track } from "./playback";

export const chapterTrackId = (projectId: string, index: number): string =>
  `chapter ${projectId} ${index}`;

/** A recorded chapter. When it is over the next recorded one follows, as on any player. */
export function chapterTrack(
  projectId: string,
  chapter: ChapterInfo,
  chapters: readonly ChapterInfo[],
): Track {
  const next = chapters.find((c) => c.index > chapter.index && c.has_audio && !c.excluded);
  return {
    id: chapterTrackId(projectId, chapter.index),
    // The duration changes with every new recording, which makes the browser fetch it afresh.
    source: `/api${at`/projects/${projectId}/audio/${chapter.index}`}?length=${chapter.duration_s ?? 0}`,
    title: chapterName(chapter.title, chapter.index),
    ...(next ? { onEnd: () => void playback.play(chapterTrack(projectId, next, chapters)) } : {}),
  };
}
