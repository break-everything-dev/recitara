import { type RefObject, useLayoutEffect } from "react";

import { stackNotes } from "@/model/margin";

/**
 * Places notes next to their anchors in running text.
 *
 * Anchors are elements with `data-anchor="<id>"` in the text; notes are elements with
 * `data-note="<id>"` in the margin and use `top: var(--place)`. The place is written
 * straight to the element: it follows from the layout, so React has no use for it.
 */
export function useMargin(
  text: RefObject<HTMLElement | null>,
  margin: RefObject<HTMLElement | null>,
  gap: number,
): void {
  // Runs after every render on purpose: any change to the text may move a line.
  useLayoutEffect(() => placeNotes(text.current, margin.current, gap));

  useLayoutEffect(() => {
    if (!text.current) return;
    const again = () => placeNotes(text.current, margin.current, gap);
    const observer = new ResizeObserver(again);
    observer.observe(text.current);
    void document.fonts.ready.then(again);
    return () => observer.disconnect();
  }, [text, margin, gap]);
}

function placeNotes(text: HTMLElement | null, margin: HTMLElement | null, gap: number): void {
  if (!text || !margin) return;
  const origin = text.getBoundingClientRect().top;
  const elements = new Map<string, HTMLElement>();
  for (const note of margin.querySelectorAll<HTMLElement>("[data-note]")) {
    elements.set(note.dataset.note ?? "", note);
  }
  const notes = [...elements].flatMap(([id, note]) => {
    const anchor = text.querySelector(`[data-anchor="${CSS.escape(id)}"]`);
    // The first rectangle of a wrapped line is where that line begins.
    const top = anchor?.getClientRects()[0]?.top;
    return top === undefined ? [] : [{ id, top: top - origin, height: note.offsetHeight }];
  });
  for (const [id, top] of stackNotes(notes, gap)) {
    elements.get(id)?.style.setProperty("--place", `${top}px`);
  }
}
