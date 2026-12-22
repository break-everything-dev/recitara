/** The shelf of the mock server. Only The Canterville Ghost has text; the others are spines. */

import type {
  BookMetadata,
  Cast,
  Chapter,
  ChapterReport,
  ChapterScript,
  ClipReport,
  Omission,
  OutputFile,
  ProductionSettings,
  Stages,
  StageState,
  TimelineEntry,
} from "../../src/api/types";
import { cantervilleCast } from "./cast";
import { longCast } from "./longCast";
import { settings } from "./services";
import { chapters, place, scripts } from "./text";

export interface MockProject {
  id: string;
  metadata: BookMetadata;
  settings: ProductionSettings;
  analysedWith: string;
  pronunciations: Record<string, string>;
  updatedAt: string;
  chapters: { chapter: Chapter; words: number; excluded: boolean }[];
  omissions: Omission[];
  cast: Cast | null;
  scripts: ChapterScript[];
  /** Chapters that have audio, with what the check found. */
  recordings: Map<number, { timeline: TimelineEntry[]; report: ChapterReport }>;
  output: OutputFile[];
  /** Doubts about how the book was read. */
  warnings: string[];
}

const metadata = (title: string, author: string, changes: Partial<BookMetadata> = {}) => ({
  title,
  author,
  language: "en",
  year: "",
  series: "",
  series_index: "",
  translator: "",
  description: "",
  source_url: "",
  ...changes,
});

const wordsIn = (text: string) => text.split(/\s+/).filter(Boolean).length;

/** Problems a real check might find, by segment. */
const FINDINGS: Record<string, (clip: ClipReport) => ClipReport> = {
  "c0-p13-s1": (clip) => ({
    ...clip,
    attempts: 3,
    transcript: {
      ...clip.transcript,
      verdict: "warn",
      match: 0.93,
      heard: clip.expected.replace("Eleanore", "Eleanor"),
      issues: [{ kind: "different", expected: "Eleanore", heard: "Eleanor", word_index: 6 }],
    },
  }),
  "c0-p16-s2": (clip) => ({
    ...clip,
    attempts: 3,
    transcript: {
      ...clip.transcript,
      verdict: "fail",
      match: 0.81,
      heard: "guess the old country is so overpopulated they have not decent weather for everybody",
      issues: [
        { kind: "missing", expected: "I", heard: "", word_index: 0 },
        { kind: "missing", expected: "that", heard: "", word_index: 8 },
        { kind: "missing", expected: "enough", heard: "", word_index: 12 },
      ],
    },
  }),
};

export function record(project: MockProject, index: number): void {
  const script = project.scripts[index];
  const chapter = project.chapters[index]?.chapter;
  if (!script || !chapter) return;
  let time = 0.4;
  const timeline: TimelineEntry[] = [];
  const clips: ClipReport[] = script.segments.map((segment) => {
    const expected = chapter.text.slice(segment.start, segment.end);
    const duration = wordsIn(expected) / 2.7 + 0.3;
    timeline.push({ segment_id: segment.id, start_s: time, end_s: time + duration });
    const clip: ClipReport = {
      utterance_id: segment.id,
      segment_ids: [segment.id],
      speaker: segment.speaker,
      expected,
      start_s: time,
      duration_s: duration,
      attempts: 1,
      accepted: false,
      rewrites: [],
      take_id: `${segment.id}-${segment.take}`,
      audibility: {
        verdict: "pass",
        problems: [],
        words_per_minute: 162,
        loudness_db: -20,
        peak_db: -4,
        clipped_share: 0,
        silent_share: 0.1,
        longest_silence_s: 0.3,
      },
      transcript: { verdict: "pass", match: 1, heard: expected, issues: [] },
    };
    time += duration + (segment.kind === "heading" ? 1.4 : 0.35);
    return FINDINGS[segment.id]?.(clip) ?? clip;
  });
  project.recordings.set(index, {
    timeline,
    report: {
      chapter: index,
      clips,
      recogniser: "small speech recogniser",
      duration_s: time + 2.5,
      loudness_lufs: -19.1,
      peak_dbtp: -3.2,
      remarks: [],
    },
  });
}

const omission = (line: number, reason: Omission["reason"], text: string): Omission => ({
  source: place(line),
  text,
  reason,
});

const omissions: Omission[] = [
  omission(
    1,
    "licence_boilerplate",
    "Terms of use at the head of the file, not part of the book.",
  ),
  omission(
    30,
    "transcriber_note",
    "Note: the file also comes with the original illustrations.",
  ),
  omission(66, "table_of_contents", "LIST OF ILLUSTRATIONS"),
  omission(152, "illustration", "[Illustration: MISS VIRGINIA E. OTIS]"),
  omission(183, "illustration", '[Illustration: "HAD ONCE RACED OLD LORD BILTON ON HER PONY"]'),
  omission(217, "illustration", '[Illustration: "BLOOD HAS BEEN SPILLED ON THAT SPOT"]'),
  omission(
    325,
    "illustration",
    '[Illustration: "I REALLY MUST INSIST ON YOUR OILING THOSE CHAINS"]',
  ),
  omission(
    442,
    "illustration",
    '[Illustration: "THE TWINS ... AT ONCE DISCHARGED TWO PELLETS ON HIM"]',
  ),
  omission(
    1240,
    "licence_boilerplate",
    "Terms of use at the foot of the file, not part of the book.",
  ),
];

const spine = (id: string, title: string, author: string, names: string[], words: number[]) => ({
  id,
  metadata: metadata(title, author),
  settings: structuredClone(settings),
  analysedWith: "",
  pronunciations: {},
  updatedAt: "2026-01-08T09:00:00Z",
  chapters: names.map((name, index) => ({
    chapter: { index, title: name, text: name, paragraphs: [], emphasis: [] },
    words: words[index % words.length] ?? 3000,
    excluded: false,
  })),
  omissions: [],
  cast: null as Cast | null,
  scripts: [],
  recordings: new Map() as MockProject["recordings"],
  output: [],
  warnings: [] as string[],
});

const numbered = (count: number, label = "Chapter") =>
  Array.from({ length: count }, (_, index) => `${label} ${index + 1}`);

const HOLMES = [
  "A Scandal in Bohemia",
  "The Red-Headed League",
  "A Case of Identity",
  "The Boscombe Valley Mystery",
  "The Five Orange Pips",
  "The Man with the Twisted Lip",
  "The Adventure of the Blue Carbuncle",
];

export function createProjects(): MockProject[] {
  const canterville: MockProject = {
    ...spine("canterville", "The Canterville Ghost", "Oscar Wilde", [], []),
    metadata: metadata("The Canterville Ghost", "Oscar Wilde", { year: "1887" }),
    analysedWith: "anthropic:claude-opus-4-8",
    updatedAt: "2026-01-12T18:20:00Z",
    chapters: chapters.map((chapter) => ({
      chapter,
      words: wordsIn(chapter.text),
      excluded: false,
    })),
    omissions: structuredClone(omissions),
    cast: structuredClone(cantervilleCast),
    scripts: structuredClone(scripts),
  };
  record(canterville, 0);
  record(canterville, 1);

  const middlemarch: MockProject = {
    ...spine("middlemarch", "Middlemarch", "George Eliot", numbered(86), [3900, 2700, 4400]),
    cast: structuredClone(longCast),
    analysedWith: "anthropic:claude-opus-4-8",
  };

  const holmes: MockProject = {
    ...spine("holmes", "The Adventures of Sherlock Holmes", "Arthur Conan Doyle", HOLMES, [8500]),
    cast: { ...structuredClone(cantervilleCast), title: "The Adventures of Sherlock Holmes" },
  };
  holmes.chapters.forEach((_, index) => {
    const report: ChapterReport = {
      chapter: index,
      clips: [],
      recogniser: "",
      duration_s: 3300 + index * 95,
      loudness_lufs: -19,
      peak_dbtp: -3,
      remarks: [],
    };
    holmes.recordings.set(index, { timeline: [], report });
  });
  holmes.output = holmes.chapters.map(({ chapter }, index) => ({
    name: `${String(index + 1).padStart(2, "0")} ${chapter.title}.mp3`,
    size: 52_000_000 + index * 1_300_000,
    format: "mp3",
    chapter: index,
  }));

  return [
    canterville,
    middlemarch,
    holmes,
    {
      ...spine("worlds", "The War of the Worlds", "H. G. Wells", numbered(27), [2100, 2600]),
      warnings: [
        "Chapter 9 is more than three times as long as most others. Perhaps a heading was missed.",
      ],
    },
    spine(
      "frankenstein",
      "Frankenstein; Or, The Modern Prometheus",
      "Mary Wollstonecraft Shelley",
      ["Letter 1", "Letter 2", ...numbered(24)],
      [3100],
    ),
    spine(
      "jekyll",
      "The Strange Case of Dr Jekyll and Mr Hyde",
      "Robert Louis Stevenson",
      numbered(10),
      [2600],
    ),
    spine(
      "wallpaper",
      "The Yellow Wallpaper",
      "Charlotte Perkins Gilman",
      ["The Yellow Wallpaper"],
      [6000],
    ),
  ];
}

const stage = (done: boolean, pending: number[] = [], stale = false): StageState => ({
  done,
  stale,
  pending,
  remix_only: [],
  message: "",
});

export function stagesOf(project: MockProject): Stages {
  const included = project.chapters.filter((c) => !c.excluded).map((c) => c.chapter.index);
  const missing = included.filter((index) => !project.recordings.has(index));
  const cast = project.cast !== null;
  return {
    ingested: stage(true),
    analysed: stage(cast, cast ? [] : included),
    cast: stage(cast),
    rendered: stage(cast && missing.length === 0, missing),
    exported: stage(project.output.length > 0),
  };
}

export const linesToCheck = (script: ChapterScript | undefined): number =>
  script?.segments.filter((s) => s.speaker_basis !== "user" && s.speaker_confidence < 0.6).length ??
  0;

/** A book that was just added: the excerpts, not read yet. */
export function newProject(id: string, title: string, author: string): MockProject {
  const [canterville] = createProjects();
  if (!canterville) throw new Error("The shelf is empty");
  return {
    ...canterville,
    id,
    metadata: metadata(title, author),
    analysedWith: "",
    cast: null,
    scripts: [],
    recordings: new Map(),
    output: [],
  };
}
