/** Small, complete values for tests; name only what matters. */

import type {
  ChapterInfo,
  Character,
  ClipReport,
  EngineEntry,
  Job,
  ProjectSummary,
  Segment,
  StageState,
  WordIssue,
} from "@/api/types";
import { PLAIN } from "@/model/delivery";
import { neutralDesign } from "@mock/data/cast";
import { engines } from "@mock/data/services";

export const segment = (changes: Partial<Segment> = {}): Segment => ({
  id: "c0-p1-s0",
  start: 0,
  end: 10,
  paragraph: 1,
  kind: "dialogue",
  speaker: "otis",
  speaker_basis: "inferred",
  speaker_confidence: 0.9,
  delivery: PLAIN,
  take: 0,
  ...changes,
});

export const character = (changes: Partial<Character> = {}): Character => ({
  id: "otis",
  name: "Mr. Otis",
  aliases: [],
  role: "main",
  summary: "",
  traits: [],
  design: neutralDesign(),
  voices: {},
  phases: [],
  phases_edited: false,
  reuse_voice: true,
  voice_locked: false,
  line_count: 1,
  ...changes,
});

export const job = (changes: Partial<Job> = {}): Job => ({
  id: "job-1",
  kind: "render",
  subject: "book",
  state: "running",
  stage: "render",
  done: 0,
  total: 100,
  message: "",
  chapter: null,
  line: "",
  question: null,
  error: "",
  interrupted: false,
  result: null,
  created_at: "2026-01-01T10:00:00Z",
  started_at: "2026-01-01T10:00:00Z",
  finished_at: null,
  ...changes,
});

export const chapter = (index: number, changes: Partial<ChapterInfo> = {}): ChapterInfo => ({
  index,
  title: `Chapter ${index + 1}`,
  words: 1000,
  has_script: true,
  has_audio: false,
  stale: false,
  remix_only: false,
  duration_s: null,
  excluded: false,
  checks: null,
  lines_to_check: 0,
  ...changes,
});

const stage = (done: boolean, pending: number[] = []): StageState => ({
  done,
  stale: false,
  pending,
  remix_only: [],
  message: "",
});

export function book(
  done: { analysed?: boolean; pending?: number[] },
  changes: Partial<ProjectSummary> = {},
): ProjectSummary {
  const pending = done.pending ?? [0, 1, 2];
  return {
    id: "book",
    title: "A Book",
    author: "Somebody",
    words: 3000,
    chapters: 3,
    stages: {
      ingested: stage(true),
      analysed: stage(done.analysed ?? false),
      cast: stage(done.analysed ?? false),
      rendered: stage(pending.length === 0, pending),
      exported: stage(false),
    },
    updated_at: null,
    has_cover: false,
    problem: "",
    duration_s: 0,
    lines_to_check: 0,
    ...changes,
  };
}

export const engine = (id: string, changes: Partial<EngineEntry["status"]> = {}): EngineEntry => {
  const known = engines.find((entry) => entry.info.id === id);
  if (!known) throw new Error(`No engine ${id}`);
  return { ...known, status: { ...known.status, ...changes } };
};

export const clip = (issues: WordIssue[], problems: string[] = []): ClipReport => ({
  utterance_id: "u1",
  segment_ids: ["c0-p1-s0"],
  speaker: "otis",
  expected: "I guess so.",
  start_s: 3,
  duration_s: 2,
  attempts: 3,
  take_id: "t1",
  accepted: false,
  rewrites: [],
  audibility: {
    verdict: problems.length > 0 ? "warn" : "pass",
    problems,
    loudness_db: -20,
    peak_db: -3,
    clipped_share: 0,
    silent_share: 0,
    longest_silence_s: 0,
    words_per_minute: 150,
  },
  transcript: { verdict: issues.length > 0 ? "warn" : "pass", match: 0.9, heard: "", issues },
});
