import { describe, expect, it } from "vitest";

import { select } from "@/features/newbook/files";
import { previewPattern } from "@/model/chapterPattern";
import { bindingFor, splitTitle } from "@/model/cover";
import { automaticEngine, canInstall, enginesOf } from "@/model/engines";
import { chapterName, count, formatClock, formatLength, list } from "@/model/format";
import { describeJob, describeTimeLeft, secondsLeft } from "@/model/jobProgress";
import { nextStep } from "@/model/nextStep";
import { describeProblem } from "@/model/report";

import { book, clip, engine, job } from "../builders";

describe("the preview of a chapter pattern", () => {
  const text =
    "Title\n\nLetter 1\nTo Mrs. Saville\n\nLetter 2 was lost.\nLetter 3\n\n  LETTER 4  \n";

  it("finds headings where a block of text begins, and says in which line", () => {
    expect(previewPattern(text, String.raw`^Letter \d+$`).matches).toEqual([
      { line: 3, text: "Letter 1" },
    ]);
  });

  it("understands the flags and group names of Python", () => {
    const { matches, error } = previewPattern(text, String.raw`(?i)^letter (?P<number>\d+)$`);
    expect(error).toBe("");
    expect(matches.map((m) => m.line)).toEqual([3, 9]);
  });

  it("explains a pattern that is not finished instead of failing", () => {
    expect(previewPattern(text, "^(Letter").error).toMatch(/not complete/);
  });

  it("stays quiet while there is no pattern", () => {
    expect(previewPattern(text, "  ")).toEqual({ error: "", matches: [] });
  });
});

describe("chosen files", () => {
  const file = (path: string) => ({ file: new File(["x"], path), path });

  it("are sorted by number, not by letter", () => {
    const { files } = select([file("b/Chapter 10.txt"), file("b/Chapter 2.txt")]);
    expect(files.map((f) => f.path)).toEqual(["b/Chapter 2.txt", "b/Chapter 10.txt"]);
  });

  it("leave out what is not a book, and say so", () => {
    const { files, ignored } = select([file("book.EPUB"), file("cover.jpg"), file(".git/a.txt")]);
    expect(files.map((f) => f.path)).toEqual(["book.EPUB"]);
    expect(ignored).toEqual(["cover.jpg", ".git/a.txt"]);
  });
});

describe("the time left", () => {
  const start = Date.parse("2026-01-01T10:00:00Z");
  const after = (seconds: number) => start + seconds * 1000;

  it("is not mentioned until it means something", () => {
    expect(secondsLeft(job({ done: 1 }), after(60))).toBeNull();
    expect(secondsLeft(job({ done: 10 }), after(5))).toBeNull();
    expect(secondsLeft(job({ done: 10, started_at: null }), after(60))).toBeNull();
  });

  it("follows from the pace so far", () => {
    expect(secondsLeft(job({ done: 25 }), after(100))).toBeCloseTo(300);
  });

  it.each([
    [null, ""],
    [20, "less than a minute left"],
    [300, "about 5 min left"],
    [5400, "about 1.5 h left"],
    [7200, "about 2 h left"],
    [50000, "about 14 h left"],
  ])("puts %s seconds into words", (seconds, words) => {
    expect(describeTimeLeft(seconds)).toBe(words);
  });

  it("gives way to the reason when a job fails", () => {
    expect(describeJob(job({ state: "failed", error: "The disk is full." }))).toBe(
      "The disk is full.",
    );
  });
});

describe("what comes next for a book", () => {
  it.each([
    ["reading", book({}), "text", "Check the text"],
    ["checking", book({ analysed: true }, { lines_to_check: 12 }), "script", "Check the script"],
    ["the cast", book({ analysed: true }), "cast", "Meet the cast"],
    ["the rest", book({ analysed: true, pending: [2] }), "make", "Record the rest"],
    ["listening", book({ analysed: true, pending: [] }), "listen", "Listen"],
  ])("is %s", (_, project, section, action) => {
    expect(nextStep(project)).toMatchObject({ section, action });
  });
});

describe("engines", () => {
  it("that are ready come first in their family", () => {
    const list = [engine("chatterbox"), engine("piper"), engine("kokoro", { available: false })];
    expect(enginesOf(list, "local").map((e) => e.info.id)).toEqual([
      "piper",
      "chatterbox",
      "kokoro",
    ]);
    expect(automaticEngine(list)?.info.id).toBe("piper");
  });

  it("offer to install themselves only when the server can do it", () => {
    expect(canInstall(engine("chatterbox"))).toBe(true);
    expect(canInstall(engine("elevenlabs"))).toBe(false);
    expect(canInstall(engine("flite"))).toBe(false);
  });
});

describe("a problem in a recording", () => {
  it("is told in words", () => {
    const issues = [
      { kind: "missing" as const, expected: "I", heard: "", word_index: 0 },
      { kind: "missing" as const, expected: "that", heard: "", word_index: 4 },
      { kind: "different" as const, expected: "Eleanore", heard: "Eleanor", word_index: 6 },
    ];
    expect(describeProblem(clip(issues, ["Too quiet"]))).toBe(
      "Too quiet. We could not hear “I” and “that”. “Eleanore” sounded like “Eleanor”.",
    );
  });

  it("is never left without an explanation", () => {
    expect(describeProblem(clip([]))).not.toBe("");
  });
});

describe("words and numbers", () => {
  it("agree with each other", () => {
    expect(count(1, "line")).toBe("1 line");
    expect(count(1200, "line")).toBe("1,200 lines");
    expect(list(["a", "b", "c"])).toBe("a, b and c");
  });

  it("round lengths without ever showing sixty minutes", () => {
    expect(formatLength(59.4)).toBe("59 sec");
    expect(formatLength(3599)).toBe("1 h 00 min");
    expect(formatClock(3723)).toBe("1:02:03");
  });

  it("add “Chapter” to a bare number only", () => {
    expect(chapterName("IV", 3)).toBe("Chapter IV");
    expect(chapterName("12.", 11)).toBe("Chapter 12");
    expect(chapterName("A Case of Identity", 2)).toBe("A Case of Identity");
    expect(chapterName("", 4)).toBe("Chapter 5");
  });
});

describe("covers", () => {
  it("are the same for the same title, and move a subtitle out of the way", () => {
    expect(bindingFor("Emma")).toEqual(bindingFor("emma"));
    expect(splitTitle("Frankenstein; Or, The Modern Prometheus")).toEqual([
      "Frankenstein",
      "Or, The Modern Prometheus",
    ]);
    expect(splitTitle("Emma")).toEqual(["Emma", ""]);
  });
});
