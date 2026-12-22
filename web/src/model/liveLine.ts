/** Finds the line that is being recorded, from the few words the server mentions. */

import type { Chapter, ChapterScript, Segment } from "@/api/types";

const squeeze = (text: string) => text.replaceAll(/\s+/g, " ").trim();

/** About as much as fits on the page in large type. */
const LONGEST = 240;

export interface LiveLine {
  text: string;
  segment: Segment | null;
}

/**
 * The server sends the first words of what is being spoken, followed by " …" if there are
 * more. Here they grow back into whole sentences, and into the person who says them.
 */
export function liveLine(
  opening: string,
  chapter: Chapter | undefined,
  script: ChapterScript | undefined,
): LiveLine | null {
  const words = squeeze(opening.replace(/\s*…$/, ""));
  if (!words) return null;
  for (const segment of (chapter && script?.segments) ?? []) {
    const whole = squeeze(chapter?.text.slice(segment.start, segment.end) ?? "");
    const start = whole.indexOf(words);
    if (start >= 0) return { text: someSentences(whole.slice(start)), segment };
  }
  return { text: opening, segment: null };
}

/** Cuts a long passage after the last sentence that fits. */
function someSentences(text: string): string {
  if (text.length <= LONGEST) return text;
  const fitting = /^.*[.!?;]["'”’)]*(?=\s)/s.exec(text.slice(0, LONGEST));
  return fitting?.[0] ?? `${text.slice(0, text.lastIndexOf(" ", LONGEST))} …`;
}
