/**
 * Gives every character a highlighter pen.
 *
 * Twelve hues can be told apart; after that the same hues come back with another kind of
 * underline. Colour is only ever a help: the name is always written next to the line.
 */

import type { CSSProperties } from "react";

import type { Character } from "@/api/types";

/** Neighbours in this order are far apart on the colour wheel, so leading parts never clash. */
const HUES = [28, 250, 150, 318, 85, 195, 355, 278, 120, 55, 220, 300] as const;
const UNDERLINES = ["solid", "dashed", "dotted", "double"] as const;

export interface VoiceColour {
  hue: number;
  underline: (typeof UNDERLINES)[number];
}

export type VoiceColours = ReadonlyMap<string, VoiceColour>;

/** The narrator stays black on white: the book itself has no colour. */
export function assignColours(characters: readonly Character[]): VoiceColours {
  const speaking = characters
    .filter((c) => c.role !== "narrator")
    .toSorted((a, b) => b.line_count - a.line_count || a.id.localeCompare(b.id));
  return new Map(
    speaking.map((character, index) => [
      character.id,
      {
        hue: HUES[index % HUES.length] ?? HUES[0],
        underline: UNDERLINES[Math.floor(index / HUES.length) % UNDERLINES.length] ?? "solid",
      },
    ]),
  );
}

/** Custom properties that `.voice` rules in design/voice.css turn into real colours. */
export function voiceStyle(colour: VoiceColour | undefined): CSSProperties {
  if (!colour) return {};
  return { "--voice-hue": colour.hue, "--voice-line": colour.underline };
}
