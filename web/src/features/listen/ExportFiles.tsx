import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link } from "wouter";

import { at } from "@/api/client";
import { startJob } from "@/api/jobs";
import { queries } from "@/api/queries";
import { Button } from "@/components/Button";
import { JobStatus } from "@/components/JobStatus";
import { Problem } from "@/components/States";
import { count, formatSize, list } from "@/model/format";
import { isActive } from "@/model/jobProgress";
import { useBook } from "@/shell/BookContext";

import styles from "./ExportFiles.module.css";

/** The files to take away. */
export function ExportFiles() {
  const { id, project, chapters, job } = useBook();
  const client = useQueryClient();
  const files = useQuery(queries.output(id));
  const write = useMutation({ mutationFn: () => startJob(client, id, "export") });

  const exporting = job?.kind === "export" ? job : null;
  const { exported } = project.stages;
  const missing = chapters.filter((c) => !c.excluded && !c.has_audio).length;
  const formats = list(project.settings.output.formats.map((format) => format.toUpperCase()));
  const written = files.data ?? [];

  return (
    <section aria-labelledby="take-away" className={styles.files}>
      <h2 id="take-away">Files to take away</h2>
      {written.length > 0 && (
        <ul>
          {written.map((file) => (
            <li key={file.name}>
              <a href={`/api${at`/projects/${id}/output/${file.name}`}`} download={file.name}>
                <Download aria-hidden />
                <span>{file.name}</span>
              </a>
              <span className={styles.soft}>{formatSize(file.size)}</span>
            </li>
          ))}
        </ul>
      )}
      {exported.stale && <p>{exported.message || "Something changed since these were written."}</p>}
      {write.error && <Problem title="The files were not written">{write.error.message}</Problem>}
      {exporting && (isActive(exporting) || exporting.state === "failed") ? (
        <JobStatus job={exporting} />
      ) : (
        <>
          {missing > 0 && (
            <p className={styles.soft}>
              {count(missing, "chapter is", "chapters are")} not recorded yet and will be missing.
            </p>
          )}
          <div className={styles.action}>
            <Button
              look={written.length > 0 && !exported.stale ? "outline" : "go"}
              busy={write.isPending}
              disabled={job !== null && isActive(job)}
              onClick={() => write.mutate()}
            >
              {written.length > 0 ? `Write ${formats} files again` : `Write ${formats} files`}
            </Button>
            <Link href={`/books/${id}/make`}>Change the format</Link>
          </div>
        </>
      )}
    </section>
  );
}
