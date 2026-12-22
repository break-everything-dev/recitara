/** Finds the words that are heard at a moment of the recording. */

import type { TimelineEntry } from "@/api/types";

import type { TextRange } from "./prose";

/** Sentences of a text, as offsets. Closing quotation marks stay with their sentence. */
export function sentences(text: string): TextRange[] {
  const ranges: TextRange[] = [];
  let start = 0;
  for (const match of text.matchAll(/[.!?…]["'”’)]*\s+/g)) {
    const end = match.index + match[0].length;
    // "Mr." and "Rev." end no sentence, and nothing this short needs its own light.
    if (end - start < 40 || /\b(?:Mrs?|Dr|St|Rev|Hon|Messrs|No)\.\s+$/.test(text.slice(start, end)))
      continue;
    ranges.push({ start, end });
    start = end;
  }
  if (start < text.length) ranges.push({ start, end: text.length });
  return ranges;
}

/** The entry that is heard at a moment; in a pause, the one that was heard last. */
export const entryAt = (
  timeline: readonly TimelineEntry[],
  time: number,
): TimelineEntry | undefined => timeline.findLast((entry) => entry.start_s <= time);

/**
 * The sentence that is heard at a moment.
 *
 * The recording only tells us when a line starts and ends. Inside a long line we assume an
 * even pace, which is right to within a few words: good enough for a sentence.
 */
export function heardAt(
  timeline: readonly TimelineEntry[],
  segments: ReadonlyMap<string, TextRange>,
  text: string,
  time: number,
): TextRange | null {
  const entry = entryAt(timeline, time);
  const segment = entry && segments.get(entry.segment_id);
  if (!segment) return null;
  const share = Math.min(1, (time - entry.start_s) / Math.max(0.1, entry.end_s - entry.start_s));
  const position = share * (segment.end - segment.start);
  const sentence = sentences(text.slice(segment.start, segment.end)).findLast(
    ({ start }) => start <= position,
  );
  return sentence
    ? { start: segment.start + sentence.start, end: segment.start + sentence.end }
    : segment;
}
