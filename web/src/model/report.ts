/** What the check of a recording found, in human words. */

import type { ChapterReport, ClipReport, Verdict } from "@/api/types";

import { list } from "./format";
import { typeset } from "./typeset";

const SEVERITY: Verdict[] = ["skipped", "pass", "warn", "fail"];

export function verdictOf(clip: ClipReport): Verdict {
  const worst = Math.max(
    SEVERITY.indexOf(clip.audibility.verdict),
    SEVERITY.indexOf(clip.transcript.verdict),
    clip.rewrites.length > 0 ? SEVERITY.indexOf("warn") : 0,
  );
  return SEVERITY[worst] ?? "skipped";
}

/** Lines the check had doubts about, except those a person has listened to and found fine. */
export const linesToHear = (report: ChapterReport): ClipReport[] =>
  report.clips.filter((clip) => !clip.accepted && ["warn", "fail"].includes(verdictOf(clip)));

export const wasChecked = (report: ChapterReport): boolean =>
  report.clips.some((clip) => verdictOf(clip) !== "skipped");

const quoted = (words: string[]) => list(words.map((word) => `“${typeset(word)}”`));

/** One or two sentences that tell a listener what to listen for. */
export function describeProblem(clip: ClipReport): string {
  const { issues } = clip.transcript;
  const missing = issues.filter((i) => i.kind === "missing").map((i) => i.expected);
  const extra = issues.filter((i) => i.kind === "extra").map((i) => i.heard);
  const swapped = issues.filter((i) => i.kind === "different");
  const sentences = [
    ...clip.audibility.problems.map((problem) => `${problem.replace(/\.$/, "")}.`),
    ...(missing.length > 0 ? [`We could not hear ${quoted(missing)}.`] : []),
    ...(extra.length > 0 ? [`We heard ${quoted(extra)}, which is not in the book.`] : []),
    ...clip.rewrites.map(
      (r) => `The voice was asked to say “${typeset(r.spoken)}” for “${typeset(r.written)}”.`,
    ),
    ...swapped.map((i) => `“${typeset(i.expected)}” sounded like “${typeset(i.heard)}”.`),
  ];
  return sentences.join(" ") || "The recording and the page do not quite agree.";
}
