import type { Ref } from "react";

import type { ChapterScript, Segment } from "@/api/types";
import { goesOn, needsCheck } from "@/model/attribution";
import { describeDelivery } from "@/model/delivery";
import { type VoiceColours, voiceStyle } from "@/model/voiceColour";

import styles from "./ScriptPage.module.css";

interface MarginNamesProps {
  script: ChapterScript;
  colours: VoiceColours;
  nameOf: (speaker: string) => string;
  ref: Ref<HTMLDivElement>;
}

/** What to write next to a line; nothing if the same voice goes on in the same manner. */
function note(
  segment: Segment,
  before: Segment | undefined,
): { named: boolean; how: string } | null {
  const how = describeDelivery(segment.delivery);
  if (!goesOn(segment, before)) return { named: true, how };
  if (before && describeDelivery(before.delivery) === how) return null;
  return { named: false, how: `then ${how || "plainly"}` };
}

/** Who speaks, and how, next to the line where it begins. */
export function MarginNames({ script, colours, nameOf, ref }: MarginNamesProps) {
  const spoken = script.segments.filter((s) => colours.has(s.speaker) || s.speaker === "unknown");
  return (
    // Every line says its speaker itself; for the ear, this would be the same again.
    <div ref={ref} className={styles.names} aria-hidden>
      {spoken.map((segment, index) => {
        const news = note(segment, spoken[index - 1]);
        if (!news) return null;
        return (
          <div
            key={segment.id}
            data-note={segment.id}
            className={`voice ${styles.name}`}
            style={voiceStyle(colours.get(segment.speaker))}
          >
            {news.named && (
              <span>
                {nameOf(segment.speaker)}
                {needsCheck(segment) && <strong>?</strong>}
              </span>
            )}
            {news.how && <span className={styles.how}>{news.how}</span>}
          </div>
        );
      })}
    </div>
  );
}
