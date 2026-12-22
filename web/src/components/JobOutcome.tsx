import type { Job } from "@/api/types";

import styles from "./JobOutcome.module.css";

/** What a finished job wants to say: its result, and anything worth knowing about it. */
export function JobOutcome({ job }: { job: Job }) {
  if (job.state !== "succeeded" || !job.result) return null;
  const { summary, warnings } = job.result;
  return (
    <div className={styles.outcome} data-warnings={warnings.length > 0 || undefined}>
      <p>{summary}</p>
      {warnings.map((warning) => (
        <p key={warning}>{warning}</p>
      ))}
    </div>
  );
}
