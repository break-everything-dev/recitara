/** Jobs that pretend to work: they count through steps on a timer and can be cancelled. */

import type { Job, JobKind } from "../src/api/types";

export interface Step {
  stage: string;
  chapter?: number;
  line?: string;
  /** Runs when the step is finished, e.g. to add a recording. */
  effect?: () => void;
}

const over = (job: Job) => job.state !== "queued" && job.state !== "running";

export class Jobs {
  private readonly jobs: Job[] = [];
  private readonly listeners = new Map<string, Set<(job: Job) => void>>();

  constructor(private readonly stepMs: number) {}

  about(subject: string | null): Job[] {
    return this.jobs.filter((job) => !subject || job.subject === subject).toReversed();
  }

  get(id: string): Job | undefined {
    return this.jobs.find((job) => job.id === id);
  }

  start(kind: JobKind, subject: string, steps: Step[], startAt = 0): Job {
    const id = `job-${this.jobs.length + 1}`;
    const began = new Date(Date.now() - startAt * this.stepMs).toISOString();
    const job: Job = {
      id,
      kind,
      subject,
      state: "running",
      done: startAt,
      total: steps.length,
      error: "",
      interrupted: false,
      result: null,
      created_at: began,
      started_at: began,
      finished_at: null,
      ...this.position(steps[startAt]),
    };
    this.jobs.push(job);
    const timer = setInterval(() => {
      const now = this.get(id);
      if (!now || over(now)) {
        clearInterval(timer);
        return;
      }
      steps[now.done]?.effect?.();
      const done = now.done + 1;
      const next = steps[done];
      this.change(id, next ? { done, ...this.position(next) } : { done, state: "succeeded" });
    }, this.stepMs);
    return job;
  }

  cancel(id: string): Job | undefined {
    const job = this.get(id);
    if (job && !over(job)) this.change(id, { state: "cancelled", message: "Cancelled." });
    return this.get(id);
  }

  /** Server-sent events: the state now, then every change until the job ends. */
  events(id: string): ReadableStream<Uint8Array> {
    const encoder = new TextEncoder();
    let listener: ((job: Job) => void) | undefined;
    return new ReadableStream({
      start: (controller) => {
        listener = (job) => {
          controller.enqueue(encoder.encode(`data: ${JSON.stringify(job)}\n\n`));
          if (!over(job)) return;
          if (listener) this.listeners.get(id)?.delete(listener);
          controller.close();
        };
        const existing = this.listeners.get(id) ?? new Set();
        this.listeners.set(id, existing.add(listener));
        const job = this.get(id);
        if (job) listener(job);
      },
      cancel: () => {
        if (listener) this.listeners.get(id)?.delete(listener);
      },
    });
  }

  private position(step: Step | undefined): Pick<Job, "stage" | "message" | "chapter" | "line"> {
    const chapter = step?.chapter ?? null;
    return {
      stage: step?.stage ?? "",
      message: chapter === null ? "" : `Chapter ${chapter + 1}`,
      chapter,
      line: step?.line ?? "",
    };
  }

  private change(id: string, changes: Partial<Job>): void {
    const index = this.jobs.findIndex((job) => job.id === id);
    const job = this.jobs[index];
    if (!job) return;
    const changed = { ...job, ...changes };
    this.jobs[index] = changed;
    this.listeners.get(id)?.forEach((listener) => listener(changed));
  }
}
