import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link } from "wouter";

import { at } from "@/api/client";
import { startJob } from "@/api/jobs";
import { queries } from "@/api/queries";
import type { ChapterInfo, OutputFile } from "@/api/types";
import { Button } from "@/components/Button";
import { CopyButton } from "@/components/CopyButton";
import { JobStatus } from "@/components/JobStatus";
import { Problem } from "@/components/States";
import { count, formatSize, list } from "@/model/format";
import { isActive } from "@/model/jobProgress";
import { useBook } from "@/shell/BookContext";

import styles from "./TakeAway.module.css";

/** The server only leaves chapters out if it is told which ones to take. */
function chaptersQuery(chapters: readonly ChapterInfo[]): string {
  const included = chapters.filter((c) => !c.excluded);
  const recorded = included.filter((c) => c.has_audio);
  if (recorded.length === included.length) return "";
  return `?${recorded.map((c) => `chapters=${c.index}`).join("&")}`;
}

/** The finished audiobook as files: at the top, because it is what all of this was for. */
export function TakeAway() {
  const { id, project, chapters, job } = useBook();
  const client = useQueryClient();
  const { data: files = [] } = useQuery(queries.output(id));
  const write = useMutation({
    mutationFn: () => startJob(client, id, "export", null, chaptersQuery(chapters)),
  });

  const { stale } = project.stages.exported;
  const missing = chapters.filter((c) => !c.excluded && !c.has_audio).length;
  const formats = list(project.settings.output.formats.map((format) => format.toUpperCase()));
  const exporting = job?.kind === "export" ? job : null;
  const ready = files.length > 0;

  if (exporting && (isActive(exporting) || exporting.state === "failed")) {
    return (
      <section className={styles.band} aria-label="Files to take away">
        <JobStatus job={exporting} />
        {exporting.state === "failed" && (
          <Button busy={write.isPending} onClick={() => write.mutate()}>
            Try again
          </Button>
        )}
      </section>
    );
  }
  return (
    <section className={styles.band} data-ready={ready || undefined} aria-labelledby="take-away">
      <div className={styles.head}>
        <div>
          <h2 id="take-away">{ready ? "Your audiobook is ready" : "Take it with you"}</h2>
          <p className={styles.soft}>
            {ready ? describeFiles(files) : `As ${formats}, for any player.`}{" "}
            {missing > 0 &&
              `${count(missing, "chapter is", "chapters are")} not recorded yet and ${ready ? "are" : "will be"} missing. `}
            <Link href={`/books/${id}/make`}>Change the format</Link>
          </p>
        </div>
        <div className={styles.actions}>
          {ready && (
            <a href={`/api${at`/projects/${id}/output.zip`}`} download className={styles.all}>
              <Download aria-hidden />
              Download everything
            </a>
          )}
          <Button
            look={ready && !stale ? "quiet" : ready || missing > 0 ? "outline" : "go"}
            busy={write.isPending}
            disabled={job !== null && isActive(job)}
            onClick={() => write.mutate()}
          >
            {ready ? "Write the files again" : `Write ${formats} files`}
          </Button>
        </div>
      </div>
      {ready && stale && (
        <p className={styles.stale}>
          {project.stages.exported.message || "Something changed since these files were written."}
        </p>
      )}
      {write.error && <Problem title="The files were not written">{write.error.message}</Problem>}
      {ready && <SingleFiles files={files} folder={project.output_folder} />}
    </section>
  );
}

const describeFiles = (files: readonly OutputFile[]): string =>
  `${count(files.length, "file")}, ${formatSize(files.reduce((sum, file) => sum + file.size, 0))}.`;

function SingleFiles({ files, folder }: { files: OutputFile[]; folder: string }) {
  const { id } = useBook();
  return (
    <details className={styles.single}>
      <summary>Single files, and where they are</summary>
      <p className={styles.folder}>
        <span>
          They are also in the folder <code>{folder}</code>
        </span>
        <CopyButton text={folder} size="small">
          Copy the folder’s name
        </CopyButton>
      </p>
      <ul>
        {files.map((file) => (
          <li key={file.name}>
            <a href={`/api${at`/projects/${id}/output/${file.name}`}`} download={file.name}>
              <Download aria-hidden />
              <span>{file.name}</span>
            </a>
            <span className={styles.soft}>{formatSize(file.size)}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
