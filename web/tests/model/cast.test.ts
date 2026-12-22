import { describe, expect, it } from "vitest";

import type { VoicePhase } from "@/api/types";
import { filterCast, groupByRole, isMostlyInferred } from "@/model/castList";
import { laterPhase, voiceStretches, withPhase } from "@/model/phases";
import { assignColours } from "@/model/voiceColour";
import { accentWord, describeVoice, genderWord } from "@/model/voiceWords";
import { cantervilleCast, neutralDesign } from "@mock/data/cast";
import { longCast } from "@mock/data/longCast";

import { chapter, character } from "../builders";

const { characters } = cantervilleCast;
const names = (list: { name: string }[]) => list.map((c) => c.name);

describe("the description of a voice", () => {
  it("lists what is known, and says where each part comes from", () => {
    const virginia = characters.find((c) => c.id === "virginia-otis");
    if (!virginia) throw new Error("Virginia is missing");
    expect(describeVoice(virginia.design).slice(0, 3)).toEqual([
      { attribute: "gender", text: "a girl’s voice", basis: "documented" },
      { attribute: "age", text: "about 15", basis: "documented" },
      { attribute: "pitch", text: "rather high", basis: "inferred" },
    ]);
  });

  it("does not make things up about somebody the book is silent about", () => {
    expect(describeVoice(neutralDesign()).map((p) => p.text)).toEqual([
      "a voice of no particular gender",
    ]);
  });

  it("calls children girls and boys", () => {
    expect(genderWord("male", 9)).toBe("a boy’s voice");
    expect(genderWord("male", 40)).toBe("a man’s voice");
    expect(genderWord("neutral", 7)).toBe("a child’s voice");
  });

  it.each([
    ["en-GB", "British English"],
    ["en-GB (rural)", "British English, rural"],
    ["somewhere in the north", "somewhere in the north"],
    ["", ""],
  ])("reads the accent %s", (tag, words) => {
    expect(accentWord(tag)).toBe(words);
  });
});

describe("finding a character", () => {
  it("looks at other names too, and ignores capitals and accents", () => {
    expect(names(filterCast(characters, "GHOST", "all"))).toEqual(["Sir Simon de Canterville"]);
    const zoe = character({ name: "Zoë Müller" });
    expect(filterCast([zoe], "zoe mul", "all")).toEqual([zoe]);
  });

  it("combines words and filter", () => {
    expect(names(filterCast(characters, "", "locked"))).toEqual(["Lord Canterville"]);
    expect(filterCast(characters, "otis", "locked")).toEqual([]);
    expect(names(filterCast(characters, "", "phases"))).toEqual(["Sir Simon de Canterville"]);
  });

  it("tells who the book says little about", () => {
    const names = characters.filter(isMostlyInferred).map((c) => c.id);
    expect(names).toContain("narrator");
    expect(names).not.toContain("virginia-otis");
  });

  it("orders the cast like a programme: narrator, then by part and number of lines", () => {
    const groups = groupByRole(longCast.characters);
    expect(groups.map(([role]) => role)).toEqual(["narrator", "main", "supporting", "minor"]);
    const lines = groups[1]?.[1].map((c) => c.line_count) ?? [];
    expect(lines).toEqual(lines.toSorted((a, b) => b - a));
  });
});

describe("colours", () => {
  it("never give two characters the same look, even in a cast of forty-six", () => {
    const colours = assignColours(longCast.characters);
    const looks = [...colours.values()].map(({ hue, underline }) => `${hue} ${underline}`);
    expect(looks).toHaveLength(46);
    expect(new Set(looks).size).toBe(46);
    expect(colours.has("narrator")).toBe(false);
  });
});

describe("voices that change during the book", () => {
  const book = [chapter(0), chapter(1), chapter(2, { words: 2000 })];
  const phase = (index: number, changes: Partial<VoicePhase> = {}): VoicePhase => ({
    label: `from ${index}`,
    chapter: index,
    paragraph: 0,
    design: neutralDesign(),
    glide: false,
    voices: {},
    ...changes,
  });

  it("start with the ordinary voice unless a phase begins on the first page", () => {
    const late = voiceStretches(character({ phases: [phase(2)] }), book);
    expect(late.map(({ phase, from, to }) => [phase, from, to])).toEqual([
      [null, 0, 0.5],
      [0, 0.5, 1],
    ]);
    const early = voiceStretches(character({ phases: [phase(0), phase(1)] }), book);
    expect(early.map(({ phase, from, to }) => [phase, from, to])).toEqual([
      [0, 0, 0.25],
      [1, 0.25, 1],
    ]);
  });

  it("stay in the order of the book when one is moved", () => {
    const phases = [phase(0), phase(1)];
    const moved = withPhase(phases, phase(2, { label: "moved" }), 0);
    expect(moved.map((p) => p.label)).toEqual(["from 1", "moved"]);
  });

  it("offer the second half of the book for a first change, then the chapter after", () => {
    expect(laterPhase(character(), book)).toMatchObject({ chapter: 2, paragraph: 0 });
    const changed = character({ phases: [phase(1)] });
    expect(laterPhase(changed, book).chapter).toBe(2);
    const late = character({ phases: [phase(2)] });
    expect(laterPhase(late, book)).toMatchObject({ chapter: 2, paragraph: 1 });
  });
});
