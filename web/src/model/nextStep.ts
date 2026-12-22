/** Where a book stands, and what would move it forward. */

import type { ProjectSummary } from "@/api/types";

import { count, formatLength } from "./format";

export type Section = "text" | "cast" | "script" | "make" | "listen";

export interface NextStep {
  section: Section;
  /** What is true now. */
  status: string;
  /** What the button does. */
  action: string;
  /** Finished steps out of four, for the small gauge. */
  progress: number;
}

export function nextStep(book: ProjectSummary): NextStep {
  const { stages } = book;
  const recorded = book.chapters - stages.rendered.pending.length;
  const length = book.duration_s ? formatLength(book.duration_s) : "";
  if (!stages.analysed.done) {
    return {
      section: "text",
      status: `${count(book.chapters, "chapter")}, not read yet`,
      action: "Check the text",
      progress: 1,
    };
  }
  if (stages.rendered.done) {
    return {
      section: "listen",
      status: length ? `Ready to hear, ${length}` : "Ready to hear",
      action: "Listen",
      progress: 4,
    };
  }
  if (recorded > 0) {
    return {
      section: "make",
      status: `${recorded} of ${count(book.chapters, "chapter")} recorded`,
      action: "Record the rest",
      progress: 3,
    };
  }
  if (book.lines_to_check) {
    return {
      section: "script",
      status: `${count(book.lines_to_check, "line")} to check`,
      action: "Check the script",
      progress: 2,
    };
  }
  return { section: "cast", status: "The cast is ready", action: "Meet the cast", progress: 2 };
}
