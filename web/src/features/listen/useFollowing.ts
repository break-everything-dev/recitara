import { type RefObject, useEffect, useMemo, useRef, useSyncExternalStore } from "react";

import { playback } from "@/audio/playback";
import type { Chapter, ChapterScript, TimelineEntry } from "@/api/types";
import { heardAt } from "@/model/following";
import type { TextRange } from "@/model/prose";

/** The sentence that is heard right now. Causes work only when it changes. */
export function useHeard(
  trackId: string,
  timeline: readonly TimelineEntry[],
  chapter: Chapter,
  script: ChapterScript,
): TextRange | null {
  const segments = useMemo(
    () => new Map(script.segments.map((segment) => [segment.id, segment])),
    [script],
  );
  // A string, because the store compares what it gets with `Object.is`.
  const heard = useSyncExternalStore(playback.subscribe, () => {
    const { id, time } = playback.snapshot();
    const range = id === trackId ? heardAt(timeline, segments, chapter.text, time) : null;
    return range ? `${range.start}-${range.end}` : "";
  });
  return useMemo(() => {
    const [start, end] = heard.split("-").map(Number);
    return start !== undefined && end !== undefined ? { start, end } : null;
  }, [heard]);
}

/** Leaves the page alone for a while after somebody scrolled it by hand. */
const HANDS_OFF_MS = 4000;

/** Keeps the words that are heard on screen. */
export function useAutoScroll(text: RefObject<HTMLElement | null>, heard: TextRange | null): void {
  const touched = useRef(0);

  useEffect(() => {
    const touch = () => (touched.current = Date.now());
    const events = ["wheel", "touchmove"] as const;
    events.forEach((event) => window.addEventListener(event, touch, { passive: true }));
    return () => events.forEach((event) => window.removeEventListener(event, touch));
  }, []);

  useEffect(() => {
    if (!heard || Date.now() - touched.current < HANDS_OFF_MS) return;
    const element = text.current?.querySelector("[data-heard]");
    const box = element?.getClientRects()[0];
    if (!box) return;
    const comfortable = box.top > window.innerHeight * 0.2 && box.top < window.innerHeight * 0.6;
    if (!comfortable) element.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [text, heard]);
}
