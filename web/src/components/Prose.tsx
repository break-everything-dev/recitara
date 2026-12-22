import { Fragment, type HTMLAttributes, type ReactNode, type Ref } from "react";

import type { Chapter, ChapterScript, Paragraph, Segment } from "@/api/types";
import { piecesOf, type TextRange } from "@/model/prose";
import { typeset } from "@/model/typeset";
import { type VoiceColours, voiceStyle } from "@/model/voiceColour";

import styles from "./Prose.module.css";

/** Attributes for a line; `data-…` ones are there for the style sheet of the page. */
export type LineAttributes = HTMLAttributes<HTMLElement> &
  Partial<Record<`data-${string}`, boolean>>;

export interface ProseProps {
  chapter: Chapter;
  script: ChapterScript;
  colours: VoiceColours;
  /** What a line does and how it is marked, besides its colour. */
  lineProps: (segment: Segment) => LineAttributes;
  /** Something in front of a line, e.g. the name where there is no margin for it. */
  before?: (segment: Segment, spokenBefore: Segment | undefined) => ReactNode;
  /** The words that are being spoken right now. */
  heard?: TextRange | null;
  ref?: Ref<HTMLDivElement>;
}

/** A chapter as a page of a book, with every voice in its own highlighter colour. */
export function Prose({
  chapter,
  script,
  colours,
  lineProps,
  before,
  heard = null,
  ref,
}: ProseProps) {
  const byParagraph = Map.groupBy(script.segments, (segment) => segment.paragraph);
  return (
    <div ref={ref} className={styles.prose}>
      {chapter.paragraphs.map((paragraph) => {
        const segments = byParagraph.get(paragraph.index) ?? [];
        return (
          <ParagraphBlock key={paragraph.index} paragraph={paragraph}>
            {segments.map((segment, index) => (
              <Fragment key={segment.id}>
                {index > 0 &&
                  typeset(chapter.text.slice(segments[index - 1]?.end, segment.start), "x")}
                {before?.(
                  segment,
                  segments.slice(0, index).findLast((s) => colours.has(s.speaker)),
                )}
                <Line
                  segment={segment}
                  {...{ chapter, script, colours, heard }}
                  attributes={lineProps(segment)}
                />
              </Fragment>
            ))}
          </ParagraphBlock>
        );
      })}
    </div>
  );
}

function ParagraphBlock({ paragraph, children }: { paragraph: Paragraph; children: ReactNode }) {
  if (paragraph.kind === "break") return <hr className={styles.break} />;
  const anchor = { "data-paragraph": paragraph.index };
  if (paragraph.kind === "heading") {
    return (
      <h1 className={styles.heading} {...anchor}>
        {children}
      </h1>
    );
  }
  return (
    <p className={styles.paragraph} data-kind={paragraph.kind} {...anchor}>
      {children}
    </p>
  );
}

interface LineProps extends Pick<ProseProps, "chapter" | "script" | "colours" | "heard"> {
  segment: Segment;
  attributes: LineAttributes;
}

function Line({ segment, chapter, script, colours, heard, attributes }: LineProps) {
  const colour = colours.get(segment.speaker);
  return (
    <span
      {...attributes}
      data-anchor={segment.id}
      className={`${styles.line} ${colour ? `voice ${styles.voiced}` : ""}`}
      style={voiceStyle(colour)}
    >
      {piecesOf(chapter, segment.start, segment.end, script.cues, heard).map((piece) => {
        const looks = [piece.cue && styles.cue, piece.heard && styles.heard].filter(Boolean);
        return (
          <span
            key={piece.start}
            // A selection finds its way back into the text of the chapter by this number.
            data-start={piece.start}
            className={looks.join(" ") || undefined}
            data-anchor={piece.cue ?? undefined}
            data-heard={piece.heard || undefined}
          >
            {piece.emphasis ? <em>{piece.text}</em> : piece.text}
          </span>
        );
      })}
    </span>
  );
}
