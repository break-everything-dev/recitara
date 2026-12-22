/** Cuts a stretch of text where its look changes: italics, sounds, and what is heard now. */

import type { Chapter, SoundCue } from "@/api/types";

import { typeset } from "./typeset";

export interface Piece {
  start: number;
  text: string;
  emphasis: boolean;
  /** The sound this piece mentions. */
  cue: string | null;
  /** True for the words that are being spoken right now. */
  heard: boolean;
}

/** A stretch of a chapter's text, in characters. */
export interface TextRange {
  start: number;
  end: number;
}

export function piecesOf(
  chapter: Pick<Chapter, "text" | "emphasis">,
  start: number,
  end: number,
  cues: readonly Pick<SoundCue, "id" | "at" | "until">[] = [],
  heard: TextRange | null = null,
): Piece[] {
  const inside = (offset: number) => offset > start && offset < end;
  const edges = [
    ...chapter.emphasis.flatMap((e) => [e.start, e.end]),
    ...cues.flatMap((cue) => [cue.at, cue.until]),
    ...(heard ? [heard.start, heard.end] : []),
  ].filter(inside);
  const cuts = [start, ...new Set(edges.toSorted((a, b) => a - b)), end];
  return cuts.slice(0, -1).map((from, index) => ({
    start: from,
    text: typeset(chapter.text.slice(from, cuts[index + 1]), chapter.text.charAt(from - 1)),
    emphasis: chapter.emphasis.some((e) => e.start <= from && from < e.end),
    cue: cues.find((cue) => cue.at <= from && from < cue.until)?.id ?? null,
    heard: heard !== null && heard.start <= from && from < heard.end,
  }));
}
