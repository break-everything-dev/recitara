/** What the mock server remembers, and the few rules it follows. */

import type {
  Cast,
  ChapterInfo,
  Character,
  ConfigView,
  Job,
  OutputFile,
  ProjectDetail,
  ProjectSummary,
} from "../src/api/types";
import { createProjects, linesToCheck, type MockProject, record, stagesOf } from "./data/projects";
import { engineVoice } from "./data/cast";
import * as services from "./data/services";
import { Jobs, type Step } from "./jobs";

/** A shelf of books, none at all, one being recorded, or one that is finished. */
export type Scenario = "shelf" | "empty" | "recording" | "finished";

export class MockState {
  readonly projects: MockProject[];
  readonly jobs: Jobs;
  private casts = 0;
  config: ConfigView = structuredClone(services.config);
  engines = structuredClone(services.engines);

  constructor(scenario: Scenario, stepMs: number) {
    this.jobs = new Jobs(stepMs);
    this.projects = scenario === "empty" ? [] : createProjects();
    const [first] = this.projects;
    if (!first) return;
    if (scenario === "recording") this.render(first, [2, 3, 4, 5, 6], false, 8);
    if (scenario === "finished") {
      first.chapters.forEach((_, index) => record(first, index));
      this.writeOutput(first);
    }
  }

  project(id: string): MockProject {
    const project = this.projects.find((p) => p.id === id);
    if (!project) throw new Error("This book is not in the library any more.");
    return project;
  }

  cast(project: MockProject): Cast {
    if (!project.cast) throw new Error("This book has not been analysed yet.");
    return project.cast;
  }

  character(project: MockProject, id: string): Character {
    const character = this.cast(project).characters.find((c) => c.id === id);
    if (!character) throw new Error("This character is not in the cast any more.");
    return character;
  }

  keep(project: MockProject, character: Character): Character {
    const cast = this.cast(project);
    const characters = cast.characters.map((c) => (c.id === character.id ? character : c));
    project.cast = { ...cast, characters };
    return character;
  }

  /** A changed description leads to a new voice, unless the voice is locked. */
  change(project: MockProject, character: Character): Character {
    const before = this.character(project, character.id);
    const voiced = <T extends Pick<Character, "design" | "voices">>(now: T, old: T | undefined) =>
      character.voice_locked || JSON.stringify(now.design) === JSON.stringify(old?.design)
        ? now
        : { ...now, voices: { kokoro: engineVoice(`Voice ${++this.casts}`) } };
    const phases = character.phases.map((phase, index) => voiced(phase, before.phases[index]));
    return this.keep(project, { ...voiced(character, before), phases });
  }

  summary(project: MockProject): ProjectSummary {
    const detail = this.detail(project);
    const recordings = [...project.recordings.values()];
    return {
      id: project.id,
      title: project.metadata.title,
      author: project.metadata.author,
      words: detail.words,
      chapters: detail.chapters,
      stages: detail.stages,
      updated_at: project.updatedAt,
      has_cover: false,
      problem: "",
      duration_s: recordings.reduce((sum, r) => sum + r.report.duration_s, 0),
      lines_to_check: project.scripts.reduce((sum, script) => sum + linesToCheck(script), 0),
    };
  }

  detail(project: MockProject): ProjectDetail {
    const included = project.chapters.filter((c) => !c.excluded);
    return {
      id: project.id,
      metadata: project.metadata,
      settings: project.settings,
      stages: stagesOf(project),
      engine: project.cast ? "kokoro" : "",
      words: included.reduce((sum, c) => sum + c.words, 0),
      chapters: included.length,
      created_at: project.updatedAt,
      updated_at: project.updatedAt,
      has_cover: false,
      source_files: ["book.txt"],
      passed_over: [],
      warnings: project.warnings,
      output_folder: `/home/you/Recitara/${project.id}/output`,
      analysis: project.cast
        ? { model: project.analysedWith, finished_at: project.updatedAt }
        : null,
    };
  }

  chapterInfo(project: MockProject, index: number): ChapterInfo {
    const row = project.chapters[index];
    if (!row) throw new Error("There is no such chapter.");
    const report = project.recordings.get(index)?.report;
    const clips = report?.clips ?? [];
    const having = (verdict: string) =>
      clips.filter((clip) => !clip.accepted && clip.transcript.verdict === verdict).length;
    return {
      index,
      title: row.chapter.title,
      words: row.words,
      excluded: row.excluded,
      has_script: project.scripts[index] !== undefined,
      has_audio: report !== undefined,
      stale: false,
      remix_only: false,
      duration_s: report?.duration_s ?? null,
      checks: report
        ? {
            passed: having("pass"),
            warnings: having("warn"),
            failed: having("fail"),
            accepted: clips.filter((clip) => clip.accepted).length,
            skipped: 0,
          }
        : null,
      lines_to_check: linesToCheck(project.scripts[index]),
    };
  }

  /** `again` replaces what is there; the second take always comes out right. */
  render(project: MockProject, chapters: number[], again = false, startAt = 0): Job {
    const steps: Step[] = chapters.flatMap((chapter) => {
      const text = project.chapters[chapter]?.chapter.text ?? "";
      const segments = project.scripts[chapter]?.segments ?? [];
      return segments.map((segment, position) => ({
        stage: "render",
        chapter,
        line: opening(text.slice(segment.start, segment.end)),
        ...(position === segments.length - 1
          ? { effect: () => this.finishChapter(project, chapter, again) }
          : {}),
      }));
    });
    return this.jobs.start("render", project.id, steps, startAt);
  }

  private finishChapter(project: MockProject, index: number, again: boolean): void {
    record(project, index);
    const recording = project.recordings.get(index);
    if (!again || !recording) return;
    const clips = recording.report.clips.map((clip) => ({
      ...clip,
      transcript: { verdict: "pass" as const, match: 1, heard: clip.expected, issues: [] },
    }));
    recording.report = { ...recording.report, clips };
  }

  writeOutput(project: MockProject, only: number[] = []): void {
    const included = project.chapters.filter(
      (c) => !c.excluded && (only.length === 0 || only.includes(c.chapter.index)),
    );
    project.output = project.settings.output.formats.flatMap((format): OutputFile[] =>
      format === "m4b"
        ? [{ name: `${project.metadata.title}.m4b`, size: 61_400_000, format, chapter: null }]
        : included.map(({ chapter, words }) => ({
            name: `${String(chapter.index + 1).padStart(2, "0")} ${chapter.title}.${format}`,
            size: words * 6100,
            format,
            chapter: chapter.index,
          })),
    );
  }
}

/** The first words of a line, as the server reports them. */
function opening(text: string): string {
  const words = text.split(/\s+/);
  return words.slice(0, 8).join(" ") + (words.length > 8 ? " …" : "");
}
