/** The addresses of the mock server. Same shapes as the real one, much less behind them. */

import type {
  AuditionRequest,
  Cast,
  Character,
  ConfigUpdate,
  IngestOptions,
  JobRequests,
  MergeReport,
  ProjectDetail,
  Pronunciations,
  SegmentPatch,
} from "../src/api/types";
import { engineVoice } from "./data/cast";
import { createProjects, type MockProject, newProject, stagesOf } from "./data/projects";
import * as services from "./data/services";
import type { Step } from "./jobs";
import {
  type Call,
  chapterOf,
  type Handler,
  json,
  type Method,
  nothing,
  projectOf,
  scriptOf,
} from "./call";
import { soundRoutes } from "./soundRoutes";
import type { MockState } from "./state";
import { hum, pitchFor } from "./wav";

const wav = (seconds: number, pitch: number, headers: Record<string, string> = {}) =>
  new Response(hum([{ start: 0.05, end: seconds, pitch }], seconds + 0.1), {
    headers: { "Content-Type": "audio/wav", ...headers },
  });

const recordingOf = (call: Call) => {
  const recording = projectOf(call).recordings.get(chapterOf(call));
  if (!recording) throw new Error("This chapter has not been recorded yet.");
  return recording;
};

function shelve(state: MockState, project: MockProject): Response {
  state.projects.unshift(project);
  return json(state.detail(project), 201);
}

const app: [Method, string, Handler][] = [
  ["GET", "/health", () => json({ version: "0.1.0", ffmpeg: true, ffmpeg_help: "" })],
  ["GET", "/engines", ({ state }) => json(state.engines)],
  [
    "POST",
    "/engines/:engine/install",
    ({ state, part }) => {
      const steps: Step[] = Array.from({ length: 12 }, () => ({ stage: "download" }));
      const ready = () => {
        state.engines = state.engines.map((engine) =>
          engine.info.id === part("engine")
            ? { ...engine, status: { available: true, reason: "", fix: "" } }
            : engine,
        );
      };
      steps.push({ stage: "test", effect: ready });
      return json(state.jobs.start("install_engine", part("engine"), steps), 202);
    },
  ],
  ["GET", "/llm/providers", () => json(services.providers)],
  [
    "GET",
    "/llm/providers/:provider/models",
    ({ part }) => json(services.providers.find((p) => p.id === part("provider"))?.models ?? []),
  ],
  ["GET", "/config", ({ state }) => json(state.config)],
  [
    "PUT",
    "/config",
    async ({ state, request }) => {
      const { keys, ...rest } = (await request.json()) as ConfigUpdate;
      const all = Object.entries({ ...state.config.keys, ...keys });
      state.config = {
        ...state.config,
        ...rest,
        keys: Object.fromEntries(all.map(([name, value]) => [name, value ? "set" : ""])),
      };
      return json(state.config);
    },
  ],
  [
    "GET",
    "/gutenberg/search",
    ({ query }) => {
      const words = (query.get("q") ?? "").toLowerCase().split(/\s+/);
      const matches = ({ title, author }: { title: string; author: string }) =>
        words.every((word) => `${title} ${author}`.toLowerCase().includes(word));
      return json(services.catalogue.filter(matches));
    },
  ],
  [
    "GET",
    "/sounds/preview",
    ({ query }) => {
      const description = query.get("description") ?? "";
      if (/xyz|nothing/i.test(description)) throw new Error(`No sound fits “${description}”.`);
      return wav(3, pitchFor(query.get("description") ?? "") / 2, {
        "X-Sound-Title": "Wind%20in%20beech%20trees",
        "X-Sound-Author": "A%20field%20recordist",
        "X-Sound-Licence": "CC0",
      });
    },
  ],
  ["GET", "/jobs", ({ state, query }) => json(state.jobs.about(query.get("subject")))],
  ["GET", "/jobs/:job", ({ state, part }) => json(state.jobs.get(part("job")))],
  [
    "POST",
    "/jobs/:job/answer",
    async ({ state, part, request }) => {
      const { text } = (await request.json()) as { text: string };
      return json(state.jobs.answer(part("job"), text));
    },
  ],
  ["DELETE", "/jobs/:job", ({ state, part }) => json(state.jobs.cancel(part("job")))],
  [
    "GET",
    "/jobs/:job/events",
    ({ state, part }) =>
      new Response(state.jobs.events(part("job")), {
        headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-store" },
      }),
  ],
];

const books: [Method, string, Handler][] = [
  ["GET", "/projects", ({ state }) => json(state.projects.map((p) => state.summary(p)))],
  [
    "POST",
    "/projects",
    async ({ state, request }) => {
      const form = await request.formData();
      const file = form.get("files");
      const name = file instanceof File ? file.name.replace(/\.\w+$/, "") : "Untitled";
      const options = form.get("options");
      const { title, author } = (
        typeof options === "string" ? JSON.parse(options) : {}
      ) as IngestOptions;
      return shelve(
        state,
        newProject(`book-${state.projects.length}`, title ?? name, author ?? ""),
      );
    },
  ],
  [
    "POST",
    "/projects/from-gutenberg",
    async ({ state, request }) => {
      const { ebook_id } = (await request.json()) as { ebook_id: number };
      const entry = services.catalogue.find((book) => book.id === ebook_id);
      if (!entry) throw new Error("Project Gutenberg has no book with this number.");
      return shelve(state, newProject(`pg-${ebook_id}`, entry.title, entry.author));
    },
  ],
  ["GET", "/projects/:id", (call) => json(call.state.detail(projectOf(call)))],
  [
    "PATCH",
    "/projects/:id",
    async (call) => {
      const project = projectOf(call);
      const { metadata, settings } = (await call.request.json()) as Partial<ProjectDetail>;
      project.metadata = { ...project.metadata, ...metadata };
      project.settings = {
        ...project.settings,
        ...settings,
        soundscape: { ...project.settings.soundscape, ...settings?.soundscape },
        output: { ...project.settings.output, ...settings?.output },
      };
      return json(call.state.detail(project));
    },
  ],
  [
    "DELETE",
    "/projects/:id",
    (call) => {
      call.state.projects.splice(call.state.projects.indexOf(projectOf(call)), 1);
      return nothing();
    },
  ],
  [
    "GET",
    "/projects/:id/chapters",
    (call) => {
      const project = projectOf(call);
      return json(project.chapters.map((_, index) => call.state.chapterInfo(project, index)));
    },
  ],
  [
    "GET",
    "/projects/:id/chapters/:n",
    (call) => json(projectOf(call).chapters[chapterOf(call)]?.chapter),
  ],
  [
    "PATCH",
    "/projects/:id/chapters/:n",
    async (call) => {
      const project = projectOf(call);
      const patch = (await call.request.json()) as { title?: string; excluded?: boolean };
      const row = project.chapters[chapterOf(call)];
      if (!row) throw new Error("There is no such chapter.");
      row.excluded = patch.excluded ?? row.excluded;
      row.chapter = { ...row.chapter, title: patch.title ?? row.chapter.title };
      return json(call.state.chapterInfo(project, chapterOf(call)));
    },
  ],
  ["GET", "/projects/:id/omissions", (call) => json(projectOf(call).omissions)],
  [
    "GET",
    "/projects/:id/pronunciations",
    (call) => json({ entries: projectOf(call).pronunciations }),
  ],
  [
    "PUT",
    "/projects/:id/pronunciations",
    async (call) => {
      const { entries } = (await call.request.json()) as Pronunciations;
      projectOf(call).pronunciations = entries;
      return json({ entries });
    },
  ],
];

function mergeReport({ characters }: Cast): MergeReport {
  const actions = ["reused", "new_voice", "kept"] as const;
  return {
    entries: characters.slice(0, 5).map(({ id, name }, index) => {
      const action = actions[index % 3] ?? "kept";
      const matched_with = action === "kept" ? "" : name;
      return { character_id: id, name, action, matched_with, note: "" };
    }),
  };
}

const cast: [Method, string, Handler][] = [
  ["GET", "/projects/:id/cast", (call) => json(call.state.cast(projectOf(call)))],
  [
    "PUT",
    "/projects/:id/cast",
    async (call) => json((projectOf(call).cast = (await call.request.json()) as Cast)),
  ],
  [
    "GET",
    "/projects/:id/cast/export",
    () => new Response("cast", { headers: { "Content-Type": "application/zip" } }),
  ],
  [
    "POST",
    "/projects/:id/cast/import",
    (call) => json(mergeReport(call.state.cast(projectOf(call)))),
  ],
  [
    "POST",
    "/projects/:id/cast/merge",
    async (call) => {
      const { state, request } = call;
      const project = projectOf(call);
      const { keep, absorb } = (await request.json()) as { keep: string; absorb: string };
      const kept = state.character(project, keep);
      const { name, aliases, line_count } = state.character(project, absorb);
      state.keep(project, {
        ...kept,
        aliases: [...new Set([...kept.aliases, name, ...aliases])],
        line_count: kept.line_count + line_count,
      });
      const merged = state.cast(project);
      project.cast = { ...merged, characters: merged.characters.filter((c) => c.id !== absorb) };
      project.scripts = project.scripts.map((script) => ({
        ...script,
        segments: script.segments.map((s) => (s.speaker === absorb ? { ...s, speaker: keep } : s)),
      }));
      return json(project.cast);
    },
  ],
  [
    "POST",
    "/projects/:id/cast/import-from",
    (call) => json(mergeReport(call.state.cast(projectOf(call)))),
  ],
  [
    "PUT",
    "/projects/:id/cast/:character",
    async (call) =>
      json(call.state.change(projectOf(call), (await call.request.json()) as Character)),
  ],
  [
    "POST",
    "/projects/:id/cast/:character/recast",
    (call) => {
      const project = projectOf(call);
      const character = call.state.character(project, call.part("character"));
      const names = ["George", "Emma", "Lewis", "Alice", "Fable", "Nova"];
      const pick = (offset: number) => names[(Date.now() + offset) % names.length] ?? "";
      const voice = engineVoice(`${pick(0)} 70 % + ${pick(2)} 30 %`);
      return json(call.state.keep(project, { ...character, voices: { kokoro: voice } }));
    },
  ],
  [
    "POST",
    "/projects/:id/cast/:character/audition",
    async (call) => {
      const { text } = (await call.request.json()) as AuditionRequest;
      const words = text ?? ownLine(projectOf(call), call.part("character"));
      return wav(2.4, pitchFor(call.part("character")), {
        "X-Recitara-Text": encodeURIComponent(words),
      });
    },
  ],
];

/** A line of comfortable length, as a director would pick for an audition. */
function ownLine(project: MockProject, speaker: string): string {
  const lines = project.scripts.flatMap(({ chapter, segments }) =>
    segments
      .filter((segment) => segment.speaker === speaker)
      .map(({ start, end }) => project.chapters[chapter]?.chapter.text.slice(start, end) ?? ""),
  );
  return lines.find((line) => line.length > 60 && line.length < 200) ?? lines[0] ?? "Good evening.";
}

const questionAbout = (text: string) =>
  `You prepare a book for a cast of readers. Who speaks in this chapter?\n\n${text}\n\n` +
  "Reply with one JSON object and nothing else.";

const production: [Method, string, Handler][] = [
  ["GET", "/projects/:id/script/:n", (call) => json(scriptOf(call))],
  [
    "PATCH",
    "/projects/:id/script/:n/segments/:segment",
    async (call) => {
      const { speaker, delivery } = (await call.request.json()) as SegmentPatch;
      const script = scriptOf(call);
      const segment = script.segments.find((s) => s.id === call.part("segment"));
      if (!segment) throw new Error("This line is not in the script any more.");
      const changed = {
        ...segment,
        ...(speaker ? { speaker, speaker_basis: "user" as const, speaker_confidence: 1 } : {}),
        ...(delivery ? { delivery: { ...delivery, basis: "user" as const, evidence: [] } } : {}),
      };
      script.segments = script.segments.map((s) => (s.id === segment.id ? changed : s));
      return json(changed);
    },
  ],
  [
    "POST",
    "/projects/:id/script/:n/segments/:segment/retake",
    (call) => {
      const script = scriptOf(call);
      const segment = script.segments.find((s) => s.id === call.part("segment"));
      if (!segment) throw new Error("This line is not in the script any more.");
      const changed = { ...segment, take: segment.take + 1 };
      script.segments = script.segments.map((s) => (s.id === segment.id ? changed : s));
      return json(changed);
    },
  ],
  [
    "POST",
    "/projects/:id/script/:n/segments/:segment/preview",
    (call) => {
      const segment = scriptOf(call).segments.find((s) => s.id === call.part("segment"));
      return wav(2, pitchFor(segment?.speaker ?? "narrator"));
    },
  ],
  [
    "POST",
    "/projects/:id/analyse",
    async (call) => {
      const project = projectOf(call);
      const [read] = createProjects();
      const body = (await call.request.json()) as JobRequests["analyse"] | null;
      const steps: Step[] =
        body?.provider === "relay"
          ? project.chapters.map(({ chapter }) => ({
              stage: "characters",
              chapter: chapter.index,
              question: questionAbout(chapter.text),
            }))
          : project.chapters.flatMap(({ chapter }) => [
              { stage: "characters", chapter: chapter.index },
              { stage: "script", chapter: chapter.index },
            ]);
      const keepResult = () => {
        project.cast ??= read?.cast ?? null;
        if (project.scripts.length === 0) project.scripts = read?.scripts ?? [];
      };
      steps.push({ stage: "voices", effect: keepResult });
      return json(call.state.jobs.start("analyse", project.id, steps), 202);
    },
  ],
  [
    "POST",
    "/projects/:id/render",
    async (call) => {
      const project = projectOf(call);
      const body = (await call.request.json()) as JobRequests["render"] | null;
      const chapters = body?.chapters ?? stagesOf(project).rendered.pending;
      return json(call.state.render(project, chapters, body?.force), 202);
    },
  ],
  ["GET", "/projects/:id/reports/:n", (call) => json(recordingOf(call).report)],
  [
    "POST",
    "/projects/:id/reports/:n/accept",
    async (call) => {
      const recording = recordingOf(call);
      const { utterance_id, accepted } = (await call.request.json()) as {
        utterance_id: string;
        accepted: boolean;
      };
      const clips = recording.report.clips.map((clip) =>
        clip.utterance_id === utterance_id ? { ...clip, accepted } : clip,
      );
      recording.report = { ...recording.report, clips };
      return json(recording.report);
    },
  ],
  ["GET", "/projects/:id/timeline/:n", (call) => json(recordingOf(call).timeline)],
  ["GET", "/projects/:id/audio/:n", (call) => chapterAudio(call)],
  [
    "POST",
    "/projects/:id/export",
    (call) => {
      const project = projectOf(call);
      const missing = stagesOf(project).rendered.pending.length;
      const only = call.query.getAll("chapters").map(Number);
      if (missing > 0 && only.length === 0) throw new Error("Some chapters are not recorded yet.");
      const steps: Step[] = project.chapters.map(() => ({ stage: "encode" }));
      steps.push({ stage: "tag", effect: () => call.state.writeOutput(project, only) });
      return json(call.state.jobs.start("export", project.id, steps), 202);
    },
  ],
  ["GET", "/projects/:id/output", (call) => json(projectOf(call).output)],
];

function chapterAudio(call: Call): Response {
  const { report } = recordingOf(call);
  const clips = report.clips.map((clip) => ({
    start: clip.start_s,
    end: clip.start_s + clip.duration_s,
    pitch: pitchFor(clip.speaker),
  }));
  const body = hum(clips, clips.length > 0 ? report.duration_s : 5);
  const headers = { "Content-Type": "audio/wav", "Accept-Ranges": "bytes" };
  const range = /bytes=(\d+)-(\d*)/.exec(call.request.headers.get("Range") ?? "");
  if (!range) return new Response(body, { headers });
  const from = Number(range[1]);
  const to = range[2] ? Number(range[2]) : body.length - 1;
  return new Response(body.slice(from, to + 1), {
    status: 206,
    headers: { ...headers, "Content-Range": `bytes ${from}-${to}/${body.length}` },
  });
}

export const routes = [...app, ...books, ...cast, ...production, ...soundRoutes];
