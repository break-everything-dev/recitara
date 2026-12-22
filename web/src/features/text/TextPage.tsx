import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { queries } from "@/api/queries";
import type { Job, Question } from "@/api/types";
import { Loaded } from "@/components/States";
import { count, estimateLength, formatLength, list } from "@/model/format";
import { isActive } from "@/model/jobProgress";
import { useBook } from "@/shell/BookContext";

import { BookDetails } from "./BookDetails";
import { ChapterList } from "./ChapterList";
import { Omissions } from "./Omissions";
import { QuestionDesk } from "./QuestionDesk";
import { ReadingPanel } from "./ReadingPanel";
import styles from "./TextPage.module.css";

/** What will be read, what will not, and the button that starts the first reading. */
export function TextPage() {
  const { id, project, chapters, job } = useBook();
  const omissions = useQuery(queries.omissions(id));
  const included = chapters.filter((chapter) => !chapter.excluded);
  const words = included.reduce((sum, chapter) => sum + chapter.words, 0);
  const question = useQuestion(job);
  return (
    <>
      {job && question && <QuestionDesk job={job} question={question} />}
      <div className={styles.layout}>
        <article className={styles.sheet}>
          <header className={styles.titlePage}>
            <h1>{project.metadata.title}</h1>
            {project.metadata.author && <p>{project.metadata.author}</p>}
            <BookDetails key={project.updated_at} />
          </header>
          {project.warnings.length > 0 && (
            <div className={styles.doubts} role="note">
              <h2>Please look at the chapters</h2>
              {project.warnings.map((warning) => (
                <p key={warning}>{warning}</p>
              ))}
            </div>
          )}
          <ChapterList />
          <section aria-labelledby="omissions" className={styles.omissions}>
            <h2 id="omissions">Not read aloud</h2>
            <Loaded query={omissions} what="what is left out">
              {(passages) => <Omissions omissions={passages} />}
            </Loaded>
            {project.passed_over.length > 0 && (
              <p>
                {count(project.passed_over.length, "file")} came along but cannot be read as a book:{" "}
                {list(project.passed_over)}.
              </p>
            )}
          </section>
        </article>
        <aside className={styles.side}>
          <div className={styles.promise}>
            <p className={styles.promiseWords}>
              Every word of {count(included.length, "chapter")} will be read, exactly as it is
              written.
            </p>
            <p>
              {count(words, "word")}, about {formatLength(estimateLength(words))} of listening.
            </p>
          </div>
          <ReadingPanel />
        </aside>
      </div>
    </>
  );
}

/** The question that waits for the user. While an answer is checked, it is still the last one. */
function useQuestion(job: Job | null): Question | null {
  const [last, setLast] = useState<{ job: string; question: Question } | null>(null);
  if (!job || !isActive(job)) return null;
  if (job.question && job.question !== last?.question) {
    setLast({ job: job.id, question: job.question });
  }
  return job.question ?? (last?.job === job.id ? last.question : null);
}
