import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "wouter";

import { startJob } from "@/api/jobs";
import { queries } from "@/api/queries";
import type { ConfigView, Job } from "@/api/types";
import { Button } from "@/components/Button";
import { JobOutcome } from "@/components/JobOutcome";
import { JobStatus } from "@/components/JobStatus";
import { Loaded, Problem } from "@/components/States";
import { type ModelChoice, ModelPicker } from "@/features/models/ModelPicker";
import { chapterName } from "@/model/format";
import { isActive } from "@/model/jobProgress";
import { useBook } from "@/shell/BookContext";

import styles from "./TextPage.module.css";

/** The first reading: who speaks, in what way, and what can be heard around them. */
export function ReadingPanel() {
  const { id, project, chapters, job } = useBook();
  const config = useQuery(queries.config());
  const reading = job?.kind === "analyse" ? job : null;

  if (reading && isActive(reading)) {
    const chapter = chapters.find((c) => c.index === reading.chapter);
    return (
      <section className={styles.panel}>
        <JobStatus
          job={reading}
          {...(reading.question
            ? { detail: `Question ${reading.question.number}` }
            : chapter
              ? { detail: chapterName(chapter.title, chapter.index) }
              : {})}
        />
        {!reading.question && (
          <p className={styles.soft}>
            You can close this page. The reading goes on as long as Recitara is running.
          </p>
        )}
      </section>
    );
  }

  const failed = reading?.state === "failed" ? reading : null;
  if (project.stages.analysed.done) {
    return (
      <section className={styles.panel}>
        <h2>The book has been read</h2>
        {failed && <Failure job={failed} />}
        {reading && <JobOutcome job={reading} />}
        <p>
          {project.analysis?.model
            ? `${project.analysis.model.replace(/^[^:]+:/, "")} worked out who speaks, and how.`
            : "It was read by rules, without AI."}
        </p>
        <Link href={`/books/${id}/cast`} className={styles.onward}>
          Meet the cast
        </Link>
        <details className={styles.again}>
          <summary>Read it again</summary>
          <p className={styles.soft}>
            Another model may see more. Everything you decided yourself is kept.
          </p>
          <Loaded query={config} what="your settings">
            {(settings) => <StartReading settings={settings} label="Read it again" />}
          </Loaded>
        </details>
      </section>
    );
  }
  return (
    <section className={styles.panel}>
      <h2>Find the voices</h2>
      <p>
        Before anyone speaks, the whole book is read once: who is in it, who says what, in what mood
        and where. You can correct everything afterwards.
      </p>
      {failed && <Failure job={failed} />}
      <Loaded query={config} what="your settings">
        {(settings) => <StartReading settings={settings} label="Read the book" />}
      </Loaded>
    </section>
  );
}

const Failure = ({ job }: { job: Job }) => (
  <Problem title="The last reading stopped">{job.error}</Problem>
);

function StartReading({ settings, label }: { settings: ConfigView; label: string }) {
  const { id } = useBook();
  const client = useQueryClient();
  const [choice, setChoice] = useState<ModelChoice>({
    provider: settings.llm_provider,
    model: settings.llm_model,
  });
  const start = useMutation({ mutationFn: () => startJob(client, id, "analyse", choice) });
  return (
    <div className={styles.start}>
      <ModelPicker value={choice} onChange={setChoice} />
      {start.error && <Problem title="The reading did not start">{start.error.message}</Problem>}
      <Button look="go" busy={start.isPending} onClick={() => start.mutate()}>
        {label}
      </Button>
    </div>
  );
}
