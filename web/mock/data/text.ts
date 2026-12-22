/** Turns the excerpts in book.json into chapters and scripts, the way the backend would. */

import type {
  Chapter,
  ChapterScript,
  Delivery,
  Evidence,
  Paragraph,
  Segment,
  SourceRef,
} from "../../src/api/types";
import book from "./book.json";
import { DIRECTIONS, type Line } from "./directions";

/** A line of the source file. */
export const place = (line: number): SourceRef => ({ file: "canterville.txt", line, page: null });

export const plainDelivery: Delivery = {
  emotion: "neutral",
  intensity: 0.5,
  loudness: "normal",
  pace: 1,
  vocalisations: [],
  note: "",
  basis: "default",
  evidence: [],
};

interface SourceParagraph {
  line: number;
  text: string;
  kind?: string;
}

function buildChapter(title: string, paragraphs: SourceParagraph[], index: number): Chapter {
  const first = paragraphs[0];
  if (!first) throw new Error(`Chapter ${title} has no paragraphs`);
  let text = title;
  const placed: Paragraph[] = [
    {
      index: 0,
      start: 0,
      end: title.length,
      kind: "heading",
      source: place(Math.max(1, first.line - 3)),
    },
  ];
  for (const paragraph of paragraphs) {
    text += "\n\n";
    const start = text.length;
    text += paragraph.text;
    placed.push({
      index: placed.length,
      start,
      end: text.length,
      kind: paragraph.kind === "verse" ? "verse" : "body",
      source: place(paragraph.line),
    });
  }
  return { index, title, text, paragraphs: placed, emphasis: [] };
}

export const chapters: Chapter[] = book.map(({ title, paragraphs }, index) =>
  buildChapter(title, paragraphs, index),
);

/** Finds a quotation in the book, as the backend's evidence check does. */
export function quoteFrom(chapterIndex: number, quote: string): Evidence {
  const chapter = chapters[chapterIndex];
  const start = chapter?.text.indexOf(quote) ?? -1;
  if (!chapter || start < 0) throw new Error(`Not in chapter ${chapterIndex}: ${quote}`);
  const paragraph = [...chapter.paragraphs].reverse().find((p) => p.start <= start);
  return {
    quote,
    span: { chapter: chapterIndex, start, end: start + quote.length },
    source: paragraph?.source ?? place(1),
  };
}

function* piecesOf(chapter: Chapter, paragraph: Paragraph): Generator<[number, number, boolean]> {
  const text = chapter.text.slice(paragraph.start, paragraph.end);
  if (paragraph.kind === "heading") {
    yield [paragraph.start, paragraph.end, false];
    return;
  }
  let position = 0;
  for (const match of text.matchAll(/"[^"]*(?:"|$)/g)) {
    if (match.index > position) yield [position, match.index, false];
    yield [match.index, match.index + match[0].length, true];
    position = match.index + match[0].length;
  }
  if (position < text.length) yield [position, text.length, false];
}

function buildScript(chapter: Chapter): ChapterScript {
  const directions = DIRECTIONS[chapter.index];
  if (!directions) throw new Error(`No directions for chapter ${chapter.index}`);
  const lines: (Line | null)[] = [...directions.lines];
  const segments: Segment[] = [];
  for (const paragraph of chapter.paragraphs) {
    let count = 0;
    for (const [from, to, quoted] of piecesOf(chapter, paragraph)) {
      const offset = paragraph.kind === "heading" ? 0 : paragraph.start;
      const start = trimStart(chapter.text, offset + from, offset + to);
      const end = trimEnd(chapter.text, start, offset + to);
      if (end <= start) continue;
      const line = quoted ? lines.shift() : null;
      const heading = paragraph.kind === "heading";
      segments.push({
        id: `c${chapter.index}-p${paragraph.index}-s${count}`,
        start,
        end,
        paragraph: paragraph.index,
        kind: heading ? "heading" : line ? "dialogue" : "narration",
        speaker: line?.speaker ?? "narrator",
        speaker_basis: line ? (line.basis ?? "documented") : "default",
        speaker_confidence: line?.confidence ?? (line ? 0.95 : 1),
        take: 0,
        delivery: {
          ...plainDelivery,
          ...line?.delivery,
          evidence: (line?.said ?? []).map((quote) => quoteFrom(chapter.index, quote)),
        },
      });
      count += 1;
    }
  }
  return {
    chapter: chapter.index,
    segments,
    sounds_edited: false,
    scenes: directions.scenes,
    cues: directions.cues.map(({ mention, ...cue }, index) => {
      const evidence = quoteFrom(chapter.index, mention);
      return {
        id: `c${chapter.index}-q${index}`,
        at: evidence.span.start,
        until: evidence.span.end,
        basis: "documented",
        evidence: [evidence],
        level: null,
        ...cue,
      };
    }),
  };
}

function trimStart(text: string, start: number, end: number): number {
  let position = start;
  while (position < end && /\s/.test(text.charAt(position))) position += 1;
  return position;
}

function trimEnd(text: string, start: number, end: number): number {
  let position = end;
  while (position > start && /\s/.test(text.charAt(position - 1))) position -= 1;
  return position;
}

export const scripts: ChapterScript[] = chapters.map(buildScript);
