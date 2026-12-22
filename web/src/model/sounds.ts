/** Words for rooms, sounds and how loud they are. */

import type { ProductionSettings, Room, Scene } from "@/api/types";

import { capitalise, formatPercent } from "./format";
import type { TextRange } from "./prose";

export const ROOMS: Record<Room, { choice: string; heard: string }> = {
  none: { choice: "Nowhere in particular", heard: "" },
  small_room: { choice: "A small room", heard: "sounds like a small room" },
  large_room: { choice: "A large room", heard: "sounds like a large room" },
  hall: { choice: "A hall", heard: "echoes like a hall" },
  church: { choice: "A church", heard: "echoes like a church" },
  cave: { choice: "A cave", heard: "echoes like a cave" },
  outdoors: { choice: "Outdoors", heard: "sounds like open air" },
};

/** "Sombre, comic. Sounds like a large room." */
export const describeAtmosphere = ({ mood, room }: Scene): string =>
  [mood, ROOMS[room].heard]
    .filter(Boolean)
    .map((words) => `${capitalise(words)}.`)
    .join(" ");

/** Where a sound plays: under a whole scene, or once at the words that mention it. */
export type SoundUse = "bed" | "cue";

/** How loud sounds of a kind are where nobody chose anything else. */
export const usualLevel = ({ soundscape }: ProductionSettings, use: SoundUse): number =>
  use === "bed" ? soundscape.bed_level : soundscape.cue_level;

/** A background louder than this would no longer be one; single sounds may use the whole range. */
const MOST: Record<SoundUse, number> = { bed: 0.3, cue: 1 };

export const levelRange = (use: SoundUse, level: number): { max: number; step: number } => ({
  max: Math.max(MOST[use], level),
  step: use === "bed" ? 0.01 : 0.05,
});

export const describeLevel = (level: number): string =>
  level === 0 ? "silent" : formatPercent(level);

/** What to write next to a sound about its level; nothing if it is as everywhere. */
export const levelNote = (level: number | null): string =>
  level === null ? "" : level === 0 ? "Silent" : `${formatPercent(level)} here`;

const WORD = /[\p{L}\p{N}](?:[\p{L}\p{N}'’-]*[\p{L}\p{N}])?/gu;

/** The words of a stretch of text, as offsets into the whole. */
export const wordsOf = (text: string, { start, end }: TextRange): TextRange[] =>
  Array.from(text.slice(start, end).matchAll(WORD), (match) => ({
    start: start + match.index,
    end: start + match.index + match[0].length,
  }));

/** Widens or narrows a stretch to the whole words it touches; `null` if it touches none. */
export function wholeWords(text: string, { start, end }: TextRange): TextRange | null {
  const isLetter = (offset: number) => /[\p{L}\p{N}]/u.test(text.charAt(offset));
  let from = start;
  let to = end;
  while (from > 0 && isLetter(from) && isLetter(from - 1)) from -= 1;
  while (to < text.length && isLetter(to - 1) && isLetter(to)) to += 1;
  const words = wordsOf(text, { start: from, end: to });
  const first = words[0];
  const last = words.at(-1);
  return first && last ? { start: first.start, end: last.end } : null;
}
