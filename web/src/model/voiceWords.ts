/** Describes a voice in words, attribute by attribute, so each can say where it comes from. */

import type { Basis, Gender, VoiceDesign } from "@/api/types";

import { list } from "./format";

export type VoiceAttribute = Exclude<keyof VoiceDesign, "description">;

export interface VoicePhrase {
  attribute: VoiceAttribute;
  text: string;
  basis: Basis;
}

/** Picks the first word whose limit is not exceeded. */
const scale =
  (steps: readonly (readonly [number, string])[], beyond: string) =>
  (value: number): string =>
    steps.find(([limit]) => value <= limit)?.[1] ?? beyond;

export const pitchWord = scale(
  [
    [-0.6, "very low"],
    [-0.15, "rather low"],
    [0.14, "medium pitch"],
    [0.59, "rather high"],
  ],
  "very high",
);

export const paceWord = scale(
  [
    [0.8, "slow"],
    [0.93, "unhurried"],
    [1.07, "steady pace"],
    [1.19, "brisk"],
  ],
  "quick",
);

export const energyWord = scale(
  [
    [0.2, "listless"],
    [0.4, "calm"],
    [0.6, "even-tempered"],
    [0.8, "lively"],
  ],
  "bursting with energy",
);

export function genderWord(gender: Gender, age: number): string {
  if (gender === "neutral") return age < 18 ? "a child’s voice" : "a voice of no particular gender";
  if (age < 18) return gender === "female" ? "a girl’s voice" : "a boy’s voice";
  return gender === "female" ? "a woman’s voice" : "a man’s voice";
}

const languages = new Intl.DisplayNames("en-GB", { type: "language" });

/** "en-GB (rural)" becomes "British English, rural"; anything else is shown as it is. */
export function accentWord(accent: string): string {
  const [, tag = "", note = ""] = /^([\w-]+)(?:\s*\((.+)\))?$/.exec(accent.trim()) ?? [];
  if (!tag) return accent;
  try {
    const name = languages.of(tag) ?? tag;
    return note ? `${name}, ${note}` : name;
  } catch {
    return accent;
  }
}

export const attributeWord: Record<VoiceAttribute, (design: VoiceDesign) => string> = {
  gender: (d) => genderWord(d.gender.value, d.age.value),
  age: (d) => `about ${d.age.value}`,
  pitch: (d) => pitchWord(d.pitch.value),
  pace: (d) => paceWord(d.pace.value),
  energy: (d) => energyWord(d.energy.value),
  timbre: (d) => list(d.timbre.value),
  accent: (d) => accentWord(d.accent.value),
};

const ORDER: VoiceAttribute[] = ["gender", "age", "pitch", "timbre", "pace", "energy", "accent"];

/**
 * The attributes worth mentioning, in reading order.
 *
 * What nobody stated is left out, except whose voice it is: a description has to start
 * somewhere.
 */
export function describeVoice(design: VoiceDesign): VoicePhrase[] {
  return ORDER.map((attribute) => ({
    attribute,
    text: attributeWord[attribute](design),
    basis: design[attribute].basis,
  })).filter(
    ({ attribute, text, basis }) => text && (attribute === "gender" || basis !== "default"),
  );
}
