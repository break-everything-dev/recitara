import { useQuery } from "@tanstack/react-query";

import { queries } from "@/api/queries";
import { Loaded } from "@/components/States";
import { count, estimateLength, formatLength, list } from "@/model/format";
import { useBook } from "@/shell/BookContext";

import { BookDetails } from "./BookDetails";
import { ChapterList } from "./ChapterList";
import { Omissions } from "./Omissions";
import { ReadingPanel } from "./ReadingPanel";
import styles from "./TextPage.module.css";

/** What will be read, what will not, and the button that starts the first reading. */
export function TextPage() {
  const { id, project, chapters } = useBook();
  const omissions = useQuery(queries.omissions(id));
  const included = chapters.filter((chapter) => !chapter.excluded);
  const words = included.reduce((sum, chapter) => sum + chapter.words, 0);
  return (
    <div className={styles.layout}>
      <article className={styles.sheet}>
        <header className={styles.titlePage}>
          <h1>{project.metadata.title}</h1>
          {project.metadata.author && <p>{project.metadata.author}</p>}
          <BookDetails key={project.updated_at} />
        </header>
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
  );
}
