import { type KeyboardEvent, useRef, useState } from "react";

import type { Chapter, ChapterScript, Segment, TimelineEntry } from "@/api/types";
import { type LineAttributes, Prose } from "@/components/Prose";
import type { VoiceColours } from "@/model/voiceColour";

import { useAutoScroll, useHeard } from "./useFollowing";

interface FollowAlongProps {
  chapter: Chapter;
  script: ChapterScript;
  colours: VoiceColours;
  trackId: string;
  timeline: TimelineEntry[];
  onPlayFrom: (time: number) => void;
}

/** The page being read aloud. A click on a line plays it from there. */
export function FollowAlong({
  chapter,
  script,
  colours,
  trackId,
  timeline,
  onPlayFrom,
}: FollowAlongProps) {
  const text = useRef<HTMLDivElement>(null);
  const heard = useHeard(trackId, timeline, chapter, script);
  const [focused, setFocused] = useState(script.segments[0]?.id);
  useAutoScroll(text, heard);

  const starts = new Map(timeline.map((entry) => [entry.segment_id, entry.start_s]));
  const playFrom = (segment: Segment) => {
    const start = starts.get(segment.id);
    if (start !== undefined) onPlayFrom(start);
  };

  const keys = (event: KeyboardEvent, segment: Segment) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      const next = script.segments[script.segments.indexOf(segment) + step];
      if (!next) return;
      setFocused(next.id);
      text.current?.querySelector<HTMLElement>(`[data-anchor="${CSS.escape(next.id)}"]`)?.focus();
    } else if (event.key === "Enter" || event.key === " ") playFrom(segment);
    else return;
    event.preventDefault();
  };

  const lineProps = (segment: Segment): LineAttributes =>
    // Without a timeline this is a page to read, not one to click on.
    timeline.length === 0
      ? {}
      : {
          role: "button",
          tabIndex: segment.id === focused ? 0 : -1,
          "aria-description": "Play from here",
          onFocus: () => setFocused(segment.id),
          onClick: () => playFrom(segment),
          onKeyDown: (event) => keys(event, segment),
        };

  return <Prose ref={text} {...{ chapter, script, colours, lineProps, heard }} />;
}
