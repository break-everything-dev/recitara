/** Which lines deserve a second look, and how to step through them. */

import type { Segment } from "@/api/types";

/** Below this the scan was closer to guessing than to knowing. */
const SURE_ENOUGH = 0.6;

export const needsCheck = (segment: Segment): boolean =>
  segment.speaker_basis !== "user" && segment.speaker_confidence < SURE_ENOUGH;

/** True if a line continues what the same person said earlier in the paragraph. */
export const goesOn = (segment: Segment, spokenBefore: Segment | undefined): boolean =>
  spokenBefore?.paragraph === segment.paragraph && spokenBefore.speaker === segment.speaker;

export const linesToCheck = (segments: readonly Segment[]): Segment[] =>
  segments.filter(needsCheck);

/**
 * The next (or previous) line to check, seen from the current line, going round at the end.
 *
 * The current line may itself be settled by now; its position still counts.
 */
export function neighbourToCheck(
  segments: readonly Segment[],
  current: string | null,
  direction: 1 | -1,
): Segment | null {
  const from = segments.findIndex((s) => s.id === current);
  const start = from < 0 && direction < 0 ? segments.length : from;
  for (let step = 1; step <= segments.length; step += 1) {
    const index = (start + direction * step + segments.length * 2) % segments.length;
    const candidate = segments[index];
    if (candidate && candidate.id !== current && needsCheck(candidate)) return candidate;
  }
  return null;
}
