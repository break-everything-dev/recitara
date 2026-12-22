/** Notes in a margin sit next to the line they belong to, and make room for each other. */

export interface MarginNote {
  id: string;
  /** Where the note would like to be. */
  top: number;
  height: number;
}

/** Moves notes down where they would overlap; their order never changes. */
export function stackNotes(notes: readonly MarginNote[], gap: number): Map<string, number> {
  const places = new Map<string, number>();
  let free = -Infinity;
  for (const note of notes.toSorted((a, b) => a.top - b.top)) {
    const top = Math.max(note.top, free);
    places.set(note.id, top);
    free = top + note.height + gap;
  }
  return places;
}
