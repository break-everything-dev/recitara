import { Link } from "wouter";

import { Empty } from "@/components/States";
import { isActive } from "@/model/jobProgress";
import { useBook } from "@/shell/BookContext";

import { Choices } from "./Choices";
import { EnginePicker } from "@/features/engines/EnginePicker";
import { MakePanel } from "./MakePanel";
import styles from "./MakePage.module.css";
import { OutputChoice } from "./OutputChoice";
import { Studio } from "./Studio";
import { useSettings } from "./useSettings";

/** The few decisions before the recording, and the studio while it runs. */
export function MakePage() {
  const { id, project, job } = useBook();
  const { settings, change } = useSettings();
  if (!project.stages.analysed.done) {
    return (
      <div className={styles.empty}>
        <Empty
          title="Nothing to record yet"
          action={
            <Link href={`/books/${id}/text`} className={styles.go}>
              Go to the first reading
            </Link>
          }
        >
          The recording needs a cast and a script. Both come from the first reading of the book.
        </Empty>
      </div>
    );
  }
  const recording = job?.kind === "render" && isActive(job) ? job : null;
  const choices = (
    <>
      <Choices />
      <EnginePicker value={settings.engine} onChange={(engine) => change({ engine })} />
      <OutputChoice />
    </>
  );
  return (
    <div className={styles.layout}>
      {recording ? (
        <div className={styles.sheet}>
          <h1 className="visually-hidden">Making the audiobook</h1>
          <Studio job={recording} />
          <details className={styles.later}>
            <summary>Choices for this recording</summary>
            <p className={styles.soft}>Changes count from the next chapter on.</p>
            {choices}
          </details>
        </div>
      ) : (
        <div className={styles.sheet}>
          <h1>Make the audiobook</h1>
          {choices}
        </div>
      )}
      <MakePanel recording={recording !== null} />
    </div>
  );
}
