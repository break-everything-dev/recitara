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
import * as services from "./data/services";
import { Jobs, type Step } from "./jobs";

/** A shelf of books, none at all, one being recorded, or one that is finished. */
export type Scenario = "shelf" | "empty" | "recording" | "finished";

export class MockState {
  readonly projects: MockProject[];
  readonly jobs: Jobs;
  config: ConfigView = structuredClone(services.config);
  engines = structuredClone(services.engines);

  constructor(scenario: Scenario, stepMs: number) {
    this.jobs = new Jobs(stepMs);
    this.projects = scenario === "empty" ? [] : createProjects();
    const [first] = this.projects;
    if (!first) return;
    if (scenario === "recording") this.render(first, [2, 3, 4, 5, 6], null, 8);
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
      analysis: project.cast
        ? { model: project.analysedWith, finished_at: project.updatedAt }
        : null,
    };
  }

  chapterInfo(project: MockProject, index: number): ChapterInfo {
    const row = project.chapters[index];
    if (!row) throw new Error("There is no such chapter.");
    const report = project.recordings.get(index)?.report;
    const verdicts = report?.clips.map((clip) => clip.transcript.verdict) ?? [];
    const having = (verdict: string) => verdicts.filter((v) => v === verdict).length;
    return {
      index,
      title: row.chapter.title,
      words: row.words,
      excluded: row.excluded,
      has_script: project.scripts[index] !== undefined,
      has_audio: report !== undefined,
      stale: false,
      duration_s: report?.duration_s ?? null,
      checks: report
        ? { passed: having("pass"), warnings: having("warn"), failed: having("fail"), skipped: 0 }
        : null,
      lines_to_check: linesToCheck(project.scripts[index]),
    };
  }

  render(project: MockProject, chapters: number[], only: string[] | null, startAt = 0): Job {
    const steps: Step[] = chapters.flatMap((chapter) => {
      const text = project.chapters[chapter]?.chapter.text ?? "";
      const all = project.scripts[chapter]?.segments ?? [];
      const segments = only ? all.filter((s) => only.includes(s.id)) : all;
      return segments.map((segment, position) => ({
        stage: "render",
        chapter,
        line: opening(text.slice(segment.start, segment.end)),
        ...(position === segments.length - 1
          ? { effect: () => this.finishChapter(project, chapter, only) }
          : {}),
      }));
    });
    return this.jobs.start("render", project.id, steps, startAt);
  }

  private finishChapter(project: MockProject, index: number, only: string[] | null): void {
    const known = project.recordings.get(index);
    record(project, index);
    const fresh = project.recordings.get(index);
    if (!only || !known || !fresh) return;
    // The lines that were read again come out right this time.
    const clips = known.report.clips.map((clip) =>
      clip.segment_ids.some((id) => only.includes(id))
        ? {
            ...clip,
            transcript: { verdict: "pass" as const, match: 1, heard: clip.expected, issues: [] },
          }
        : clip,
    );
    fresh.report = { ...fresh.report, clips };
  }

  writeOutput(project: MockProject): void {
    const included = project.chapters.filter((c) => !c.excluded);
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
