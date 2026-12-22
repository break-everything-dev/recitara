/** Turns a job into what a person waiting for it wants to know. */

import type { Job, JobKind, JobState } from "@/api/types";

const ACTIVE: ReadonlySet<JobState> = new Set(["queued", "running"]);

export const isActive = (job: Job): boolean => ACTIVE.has(job.state);

const DOING: Record<JobKind, string> = {
  analyse: "Reading the book",
  render: "Recording",
  export: "Writing the files",
  install_engine: "Installing",
};

const DONE: Record<JobKind, string> = {
  analyse: "The book has been read.",
  render: "The recording is finished.",
  export: "The files are ready.",
  install_engine: "Installed and ready to use.",
};

export const FINISHED_WORDS = DONE;

export const fractionDone = (job: Job): number =>
  job.total > 0 ? Math.min(1, job.done / job.total) : 0;

/** An estimate from the first moments would jump about, so say nothing until it settles. */
const MIN_FRACTION = 0.02;
const MIN_ELAPSED_S = 20;

/** Seconds left, or `null` while nobody can know. */
export function secondsLeft(job: Job, now: number): number | null {
  const fraction = fractionDone(job);
  // How long a person takes is nobody's business to guess.
  if (job.question) return null;
  if (job.state !== "running" || !job.started_at || fraction < MIN_FRACTION) return null;
  const elapsed = (now - Date.parse(job.started_at)) / 1000;
  if (!Number.isFinite(elapsed) || elapsed < MIN_ELAPSED_S) return null;
  return (elapsed / fraction) * (1 - fraction);
}

export function describeTimeLeft(seconds: number | null): string {
  if (seconds === null) return "";
  if (seconds < 50) return "less than a minute left";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `about ${minutes} min left`;
  const hours = seconds / 3600;
  return `about ${hours < 10 ? hours.toFixed(1).replace(/\.0$/, "") : Math.round(hours)} h left`;
}

export function describeJob(job: Job): string {
  switch (job.state) {
    case "queued":
      return "Waiting for another job to finish";
    case "running":
      if (job.question) return "Waiting for your answer";
      return DOING[job.kind];
    case "succeeded":
      return DONE[job.kind];
    case "cancelled":
      return "Stopped. What was finished is kept.";
    case "failed":
      return job.error || "It stopped because of a problem.";
  }
}
