import { describe, expect, it } from "vitest";

import { linesToCheck, neighbourToCheck } from "@/model/attribution";
import { heardAt, sentences } from "@/model/following";
import { liveLine } from "@/model/liveLine";
import { stackNotes } from "@/model/margin";
import { piecesOf } from "@/model/prose";
import { wholeWords } from "@/model/sounds";
import { plainOffset, typeset } from "@/model/typeset";
import { chapters, scripts } from "@mock/data/text";

import { segment } from "../builders";

describe("lines to check", () => {
  const lines = [
    segment({ id: "a", speaker_confidence: 0.4 }),
    segment({ id: "b" }),
    segment({ id: "c", speaker_confidence: 0.5 }),
    segment({ id: "d", speaker_confidence: 0.3, speaker_basis: "user" }),
  ];

  it("are the ones the reading was unsure about, unless the user has decided", () => {
    expect(linesToCheck(lines).map((l) => l.id)).toEqual(["a", "c"]);
  });

  it("can be stepped through in both directions, round and round", () => {
    expect(neighbourToCheck(lines, null, 1)?.id).toBe("a");
    expect(neighbourToCheck(lines, null, -1)?.id).toBe("c");
    expect(neighbourToCheck(lines, "a", 1)?.id).toBe("c");
    expect(neighbourToCheck(lines, "c", 1)?.id).toBe("a");
    expect(neighbourToCheck(lines, "a", -1)?.id).toBe("c");
  });

  it("start from where you are, even on a line that is settled", () => {
    expect(neighbourToCheck(lines, "b", 1)?.id).toBe("c");
    expect(neighbourToCheck(lines, "b", -1)?.id).toBe("a");
  });

  it("end when the last one has been settled", () => {
    expect(neighbourToCheck([segment({ id: "x" })], "x", 1)).toBeNull();
  });
});

describe("typeset", () => {
  it.each([
    ['"My Lord," answered he, "I will."', "“My Lord,” answered he, “I will.”"],
    ["King's College", "King’s College"],
    ["\"'When a golden girl", "“‘When a golden girl"],
    ["Mr. Ghost--I mean Sir Simon", "Mr. Ghost—I mean Sir Simon"],
    ['Art,--"having had', "Art,—“having had"],
  ])("dresses %s", (plain, dressed) => {
    expect(typeset(plain)).toBe(dressed);
  });

  it("knows from the letter before that a mark at the start of a slice closes", () => {
    expect(typeset('" she said', ".")).toBe("” she said");
  });

  it("changes no word and no letter of the book", () => {
    const words = (text: string) => text.replaceAll(/[^\p{L}\p{N}]+/gu, " ").trim();
    for (const { text } of chapters) expect(words(typeset(text))).toBe(words(text));
  });
});

describe("selected words", () => {
  const text = "He said--quite calmly--that the old door's hinge creaked.";
  const pick = (part: string) => {
    const start = text.indexOf(part);
    const range = wholeWords(text, { start, end: start + part.length });
    return range && text.slice(range.start, range.end);
  };

  it("grow to whole words and lose the blanks and commas around them", () => {
    expect(pick("ld door's hin")).toBe("old door's hinge");
    expect(pick(" creaked.")).toBe("creaked");
    expect(pick("--")).toBeNull();
  });

  it("are found again behind dashes that are shown shorter than they are", () => {
    const shown = typeset(text).indexOf("that");
    expect(text.slice(plainOffset(text, shown))).toMatch(/^that the old/);
  });
});

describe("piecesOf", () => {
  const text = "The leaves rustled softly.";
  const chapter = { text, emphasis: [{ start: 19, end: 25 }] };
  const cues = [{ id: "leaves", at: 4, until: 18 }];

  it("cuts where italics or a sound begin and end", () => {
    expect(piecesOf(chapter, 0, text.length, cues)).toMatchObject([
      { text: "The ", cue: null, emphasis: false },
      { text: "leaves rustled", cue: "leaves" },
      { text: " ", cue: null },
      { text: "softly", emphasis: true },
      { text: ".", emphasis: false },
    ]);
  });

  it("covers a line exactly when a sound reaches beyond it", () => {
    const pieces = piecesOf(chapter, 0, 10, cues);
    expect(pieces.map((p) => p.text).join("")).toBe("The leaves");
    expect(pieces.at(-1)?.cue).toBe("leaves");
  });

  it("puts every line of the book back together", () => {
    for (const script of scripts) {
      const page = chapters[script.chapter];
      if (!page) throw new Error("no such chapter");
      for (const { start, end } of script.segments) {
        const joined = piecesOf(page, start, end, script.cues).map((p) => p.text);
        expect(joined.join("")).toHaveLength(
          page.text.slice(start, end).replaceAll("--", "—").length,
        );
      }
    }
  });
});

describe("notes in the margin", () => {
  it("stay at their line and move down only as far as they must", () => {
    const places = stackNotes(
      [
        { id: "third", top: 200, height: 20 },
        { id: "first", top: 0, height: 50 },
        { id: "second", top: 30, height: 20 },
      ],
      10,
    );
    expect([...places]).toEqual([
      ["first", 0],
      ["second", 60],
      ["third", 200],
    ]);
  });
});

describe("following the recording", () => {
  const text =
    "Mr. Otis was calm and felt his own pulse, which was even. He opened the door slowly.";
  const line = { start: 100, end: 100 + text.length };
  const timeline = [
    { segment_id: "a", start_s: 0, end_s: 10 },
    { segment_id: "b", start_s: 11, end_s: 12 },
  ];
  const segments = new Map([["a", line]]);
  const page = " ".repeat(100) + text;
  const heard = (time: number) => {
    const range = heardAt(timeline, segments, page, time);
    return range && page.slice(range.start, range.end).trim();
  };

  it("does not take the full stop of a title for the end of a sentence", () => {
    expect(sentences(text)).toHaveLength(2);
  });

  it("moves from sentence to sentence inside a long line", () => {
    expect(heard(1)).toMatch(/^Mr\. Otis .* even\.$/);
    expect(heard(9)).toBe("He opened the door slowly.");
  });

  it("stays on the last sentence during a pause", () => {
    expect(heard(10.5)).toBe("He opened the door slowly.");
  });

  it("shows nothing before the first word", () => {
    expect(heardAt(timeline, segments, page, -1)).toBeNull();
  });
});

describe("liveLine", () => {
  const [page] = chapters;
  const [script] = scripts;

  it("grows a few words back into the sentence and its speaker", () => {
    const live = liveLine("“We have not cared …".replace("“", '"'), page, script);
    expect(live?.segment?.speaker).toBe("lord-canterville");
    expect(live?.text).toBe('"We have not cared to live in the place ourselves,"');
  });

  it("finds words in the middle of a long line and stops after a sentence", () => {
    const live = liveLine(
      "Her eldest son, christened Washington by his parents in …",
      page,
      script,
    );
    expect(live?.text).toMatch(/^Her eldest son/);
    expect(live?.text.length).toBeLessThanOrEqual(245);
  });

  it("shows what the server said when the text is not there yet", () => {
    expect(liveLine("Some words …", undefined, undefined)).toEqual({
      text: "Some words …",
      segment: null,
    });
    expect(liveLine("", page, script)).toBeNull();
  });
});
