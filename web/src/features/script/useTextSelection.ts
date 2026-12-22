import { type RefObject, useEffect, useState } from "react";

import type { TextRange } from "@/model/prose";
import { wholeWords } from "@/model/sounds";
import { plainOffset } from "@/model/typeset";

export interface TextSelection {
  words: TextRange;
  /** Below the end of the selection, measured from the corner of the text. */
  top: number;
  left: number;
}

/** Where in the chapter a point of the page lies. Pieces of text carry `data-start`. */
function offsetOf(node: Node, position: number, text: string): number | null {
  const element = node instanceof Element ? node : node.parentElement;
  const start = element?.closest<HTMLElement>("[data-start]")?.dataset.start;
  if (start === undefined || node.nodeType !== Node.TEXT_NODE) return null;
  return Number(start) + plainOffset(text.slice(Number(start)), position);
}

function read(page: HTMLElement, text: string): TextSelection | null {
  const selection = document.getSelection();
  if (!selection || selection.isCollapsed || selection.rangeCount === 0) return null;
  const range = selection.getRangeAt(0);
  if (!page.contains(range.commonAncestorContainer)) return null;
  const start = offsetOf(range.startContainer, range.startOffset, text);
  if (start === null) return null;
  // A triple click ends at the very beginning of the next paragraph, outside any piece.
  const end =
    offsetOf(range.endContainer, range.endOffset, text) ?? start + selection.toString().length;
  const words = wholeWords(text, { start, end });
  const last = [...range.getClientRects()].at(-1);
  if (!words || !last) return null;
  const origin = page.getBoundingClientRect();
  const left = Math.min(last.right - origin.left, origin.width - 170);
  return { words, top: last.bottom - origin.top, left: Math.max(0, left) };
}

/** Whole words the user has selected in the text, with mouse, finger or keyboard. */
export function useTextSelection(
  page: RefObject<HTMLElement | null>,
  text: string,
): TextSelection | null {
  const [selected, setSelected] = useState<TextSelection | null>(null);
  useEffect(() => {
    let frame = 0;
    const look = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        setSelected(page.current && read(page.current, text));
      });
    };
    document.addEventListener("selectionchange", look);
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("selectionchange", look);
    };
  }, [page, text]);
  return selected;
}
