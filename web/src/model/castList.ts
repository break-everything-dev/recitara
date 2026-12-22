/** Finding and ordering people in a cast that may have fifty of them. */

import type { Character, CharacterRole } from "@/api/types";

export type CastFilter = "all" | "inferred" | "locked" | "phases";

export const FILTERS: Record<CastFilter, string> = {
  all: "Everyone",
  inferred: "Mostly inferred",
  locked: "Voice locked",
  phases: "Voice changes",
};

/** True if the book itself says little or nothing about this voice. */
export function isMostlyInferred({ design }: Character): boolean {
  const { gender, age, pitch, pace, timbre, accent } = design;
  const known = [gender, age, pitch, pace, timbre, accent].filter(
    ({ basis }) => basis === "documented" || basis === "user",
  );
  return known.length < 2;
}

const PASSES: Record<CastFilter, (character: Character) => boolean> = {
  all: () => true,
  inferred: isMostlyInferred,
  locked: (c) => c.voice_locked,
  phases: (c) => c.phases.length > 1,
};

const simplify = (text: string) =>
  text.normalize("NFD").replaceAll(/\p{M}/gu, "").toLocaleLowerCase("en-GB");

export function filterCast(
  characters: readonly Character[],
  query: string,
  filter: CastFilter,
): Character[] {
  const words = simplify(query).split(/\s+/).filter(Boolean);
  return characters.filter((character) => {
    const names = simplify([character.name, ...character.aliases].join(" "));
    return PASSES[filter](character) && words.every((word) => names.includes(word));
  });
}

export const ROLE_HEADINGS: Record<CharacterRole, string> = {
  narrator: "Narrator",
  main: "Leading parts",
  supporting: "Supporting parts",
  minor: "Small parts",
  group: "Voices together",
};

const ROLE_ORDER: CharacterRole[] = ["narrator", "main", "supporting", "minor", "group"];

/** The cast list as printed in a programme: by importance, then by number of lines. */
export function groupByRole(characters: readonly Character[]): [CharacterRole, Character[]][] {
  return ROLE_ORDER.map((role): [CharacterRole, Character[]] => [
    role,
    characters.filter((c) => c.role === role).toSorted((a, b) => b.line_count - a.line_count),
  ]).filter(([, members]) => members.length > 0);
}
