/** Which note in the margin is open for writing. */

import type { ChapterScript, Scene } from "@/api/types";
import type { TextRange } from "@/model/prose";

export type OpenNote =
  | { kind: "line"; id: string }
  | { kind: "scene"; id: string }
  | { kind: "cue"; id: string }
  /** A sound that does not exist yet: at a line, and there at certain words if they are known. */
  | { kind: "new"; line: string; words: TextRange | null };

/** The line next to which a scene is noted: its first. */
export const sceneAnchor = (script: ChapterScript, scene: Scene): string =>
  script.segments.find((s) => s.paragraph >= scene.first_paragraph)?.id ?? "";

/** The line in which a position of the text lies. */
export const lineAt = (script: ChapterScript, offset: number): string | null =>
  script.segments.findLast((s) => s.start <= offset)?.id ?? null;
