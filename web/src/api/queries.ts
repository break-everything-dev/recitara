/** Everything the screens read from the server, by name. */

import { queryOptions, useQuery } from "@tanstack/react-query";

import { api, at } from "./client";
import type {
  Cast,
  CatalogueEntry,
  Chapter,
  ChapterInfo,
  ChapterReport,
  ChapterScript,
  ConfigView,
  EngineEntry,
  Health,
  Job,
  Omission,
  OutputFile,
  ProjectDetail,
  ProjectSummary,
  Pronunciations,
  ProviderEntry,
  TimelineEntry,
} from "./types";

const get = <T>(key: readonly unknown[], path: string) =>
  queryOptions({ queryKey: key, queryFn: ({ signal }) => api.get<T>(path, signal) });

export const queries = {
  health: () => get<Health>(["health"], "/health"),
  config: () => get<ConfigView>(["config"], "/config"),
  engines: () => get<EngineEntry[]>(["engines"], "/engines"),
  providers: () => get<ProviderEntry[]>(["providers"], "/llm/providers"),
  /** What a provider really offers, asked from the service itself. */
  models: (provider: string) =>
    queryOptions({
      ...get<string[]>(["models", provider], at`/llm/providers/${provider}/models`),
      staleTime: 60_000,
    }),
  gutenberg: (search: string) =>
    queryOptions({
      ...get<CatalogueEntry[]>(
        ["gutenberg", search],
        `/gutenberg/search?q=${encodeURIComponent(search)}`,
      ),
      enabled: search.trim().length > 1,
      staleTime: Infinity,
    }),

  projects: () => get<ProjectSummary[]>(["projects"], "/projects"),
  /** Jobs of a project, or of an engine that is being installed. */
  jobs: (subject: string) =>
    get<Job[]>(["jobs", subject], `/jobs?subject=${encodeURIComponent(subject)}`),
  project: (id: string) => get<ProjectDetail>(["project", id, "detail"], at`/projects/${id}`),
  chapters: (id: string) =>
    get<ChapterInfo[]>(["project", id, "chapters"], at`/projects/${id}/chapters`),
  chapter: (id: string, index: number) =>
    get<Chapter>(["project", id, "chapter", index], at`/projects/${id}/chapters/${index}`),
  omissions: (id: string) =>
    get<Omission[]>(["project", id, "omissions"], at`/projects/${id}/omissions`),
  cast: (id: string) => get<Cast>(["project", id, "cast"], at`/projects/${id}/cast`),
  pronunciations: (id: string) =>
    get<Pronunciations>(["project", id, "pronunciations"], at`/projects/${id}/pronunciations`),
  script: (id: string, index: number) =>
    get<ChapterScript>(["project", id, "script", index], at`/projects/${id}/script/${index}`),
  report: (id: string, index: number) =>
    get<ChapterReport>(["project", id, "report", index], at`/projects/${id}/reports/${index}`),
  timeline: (id: string, index: number) =>
    get<TimelineEntry[]>(["project", id, "timeline", index], at`/projects/${id}/timeline/${index}`),
  output: (id: string) => get<OutputFile[]>(["project", id, "output"], at`/projects/${id}/output`),
};

/** The names by which characters are known, or none while there is no cast. */
export function useCast(id: string) {
  return useQuery(queries.cast(id));
}
