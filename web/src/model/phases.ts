/** Where in the book a voice changes, as stretches of a line from 0 to 1. */

import type { ChapterInfo, Character, VoiceDesign, VoicePhase } from "@/api/types";

export interface VoiceStretch {
  /** Position in `character.phases`, or `null` for the voice before the first change. */
  phase: number | null;
  label: string;
  from: number;
  to: number;
  /** True if the voice drifts into this stretch during the one before. */
  glide: boolean;
  design: VoiceDesign;
}

/** How far into the book a chapter begins, by number of words. */
export function chapterStart(chapters: readonly ChapterInfo[], index: number): number {
  const total = chapters.reduce((sum, c) => sum + c.words, 0) || 1;
  const before = chapters.filter((c) => c.index < index).reduce((sum, c) => sum + c.words, 0);
  return before / total;
}

const isOpening = ({ chapter, paragraph }: VoicePhase) => chapter === 0 && paragraph === 0;

export function voiceStretches(
  character: Pick<Character, "design" | "phases">,
  chapters: readonly ChapterInfo[],
): VoiceStretch[] {
  const { design, phases } = character;
  const stretches: VoiceStretch[] = phases.map((phase, index) => ({
    phase: index,
    label: phase.label,
    from: isOpening(phase) ? 0 : chapterStart(chapters, phase.chapter),
    to: 1,
    glide: phase.glide,
    design: phase.design,
  }));
  if (!phases.some(isOpening)) {
    stretches.unshift({ phase: null, label: "At first", from: 0, to: 1, glide: false, design });
  }
  return stretches.map((stretch, index) => ({
    ...stretch,
    to: stretches[index + 1]?.from ?? 1,
  }));
}

/** Puts a changed or new phase in its place; phases always follow the order of the book. */
export function withPhase(
  phases: readonly VoicePhase[],
  phase: VoicePhase,
  index = phases.length,
): VoicePhase[] {
  const others = phases.filter((_, position) => position !== index);
  return [...others, phase].toSorted((a, b) => a.chapter - b.chapter || a.paragraph - b.paragraph);
}

/** A second voice for the later part of the book, to be adjusted by the user. */
export function laterPhase(character: Character, chapters: readonly ChapterInfo[]): VoicePhase {
  const last = character.phases.at(-1);
  const middle = chapters.find((c) => chapterStart(chapters, c.index) >= 0.5) ?? chapters.at(-1);
  const next = last ? chapters.find((c) => c.index > last.chapter) : middle;
  return {
    label: "Later",
    chapter: next?.index ?? last?.chapter ?? 0,
    paragraph: next ? 0 : (last?.paragraph ?? 0) + 1,
    glide: false,
    design: last?.design ?? character.design,
    voices: {},
  };
}

/** What the voice of a stretch is made of on an engine, e.g. "George 70 % + Lewis 30 %". */
export function voiceLabel(
  { voices, phases }: Pick<Character, "voices" | "phases">,
  phase: number | null,
  engine: string,
): string {
  const own = phase === null ? undefined : phases[phase]?.voices[engine];
  return (own ?? voices[engine])?.label ?? "";
}
