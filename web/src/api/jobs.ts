/** Follows a job as it happens. */

import { type QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { isActive } from "@/model/jobProgress";

import { api, at } from "./client";
import { queries } from "./queries";
import type { Job, JobRequests } from "./types";

/** Puts the newest state of a job into the list the screens read. */
function remember(client: QueryClient, projectId: string, job: Job): void {
  client.setQueryData<Job[]>(queries.jobs(projectId).queryKey, (jobs = []) =>
    jobs.some((known) => known.id === job.id)
      ? jobs.map((known) => (known.id === job.id ? job : known))
      : [job, ...jobs],
  );
}

/** Listens until the job is over. The browser reconnects by itself if the line drops. */
export function followJob(id: string, onChange: (job: Job) => void): () => void {
  const source = new EventSource(`/api${at`/jobs/${id}/events`}`);
  source.onmessage = (event: MessageEvent<string>) => {
    const job = JSON.parse(event.data) as Job;
    if (!isActive(job)) source.close();
    onChange(job);
  };
  return () => source.close();
}

/** The latest job of a book, kept up to date. When it ends, the book is read afresh. */
export function useProjectJob(projectId: string): Job | null {
  const client = useQueryClient();
  const { data } = useQuery(queries.jobs(projectId));
  const latest = data?.find(isActive) ?? data?.[0] ?? null;
  const following = latest && isActive(latest) ? latest.id : null;

  useEffect(() => {
    if (!following) return;
    let chapter: number | undefined;
    return followJob(following, (job) => {
      remember(client, projectId, job);
      const moved = typeof job.chapter === "number" && job.chapter !== chapter;
      if (moved && chapter !== undefined) {
        void client.invalidateQueries({ queryKey: queries.chapters(projectId).queryKey });
      }
      chapter = job.chapter ?? chapter;
      if (!isActive(job)) {
        void client.invalidateQueries({ queryKey: ["project", projectId] });
        void client.invalidateQueries({ queryKey: queries.projects().queryKey });
      }
    });
  }, [client, projectId, following]);

  return latest;
}

/** Starts a job for a book and shows it at once. */
export async function startJob<Kind extends keyof JobRequests>(
  client: QueryClient,
  projectId: string,
  kind: Kind,
  request: JobRequests[Kind] | null = null,
  query = "",
): Promise<Job> {
  const job = await api.post<Job>(at`/projects/${projectId}/${kind}` + query, request);
  remember(client, projectId, job);
  return job;
}

export const cancelJob = (id: string): Promise<Job> => api.delete<Job>(at`/jobs/${id}`);
