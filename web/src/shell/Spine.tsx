import { useQuery } from "@tanstack/react-query";
import { LibraryBig, Settings } from "lucide-react";
import { Link } from "wouter";

import { queries } from "@/api/queries";
import type { Cast } from "@/api/types";
import { Progress } from "@/components/Progress";
import { count, formatLength } from "@/model/format";
import { describeJob, fractionDone, isActive } from "@/model/jobProgress";
import type { Section } from "@/model/nextStep";

import { type OpenBook, useBook } from "./BookContext";
import { NowPlaying } from "./NowPlaying";
import styles from "./Spine.module.css";

const TABS: { section: Section; label: string }[] = [
  { section: "text", label: "Text" },
  { section: "cast", label: "Cast" },
  { section: "script", label: "Script" },
  { section: "make", label: "Make" },
  { section: "listen", label: "Listen" },
];

/** What is worth knowing about each section before you open it. */
function statusOf(section: Section, book: OpenBook, cast: Cast | undefined): string {
  const { project, chapters } = book;
  const included = chapters.filter((c) => !c.excluded);
  const sum = (value: (c: OpenBook["chapters"][number]) => number | null | undefined) =>
    included.reduce((total, chapter) => total + (value(chapter) ?? 0), 0);
  const recorded = included.filter((c) => c.has_audio).length;
  switch (section) {
    case "text":
      return count(included.length, "chapter");
    case "cast":
      return cast ? count(cast.characters.length, "voice") : "after the first reading";
    case "script": {
      if (!project.stages.analysed.done) return "after the first reading";
      const lines = sum((c) => c.lines_to_check);
      return lines > 0 ? `${count(lines, "line")} to check` : "nothing to check";
    }
    case "make":
      return recorded > 0 ? `${recorded} of ${included.length} recorded` : "not recorded yet";
    case "listen": {
      const lines = sum((c) => c.checks && c.checks.warnings + c.checks.failed);
      if (recorded === 0) return "after recording";
      return lines > 0 ? `${count(lines, "line")} to hear` : formatLength(sum((c) => c.duration_s));
    }
  }
}

/** The spine of the open book, with index tabs for its parts. */
export function Spine({ section }: { section: Section }) {
  const book = useBook();
  const { id, project, job } = book;
  const cast = useQuery({ ...queries.cast(id), enabled: project.stages.analysed.done });
  return (
    <header className={styles.spine}>
      <div className={styles.head}>
        <p className={styles.title}>{project.metadata.title}</p>
        {project.metadata.author && <p className={styles.author}>{project.metadata.author}</p>}
      </div>
      <nav aria-label="Parts of this book" className={styles.tabs}>
        {TABS.map((tab) => (
          <Link
            key={tab.section}
            href={`/books/${id}/${tab.section}`}
            aria-current={tab.section === section ? "page" : undefined}
          >
            <span className={styles.label}>{tab.label}</span>
            <span className={styles.status}>{statusOf(tab.section, book, cast.data)}</span>
          </Link>
        ))}
      </nav>
      {job && isActive(job) && (
        <Link
          href={`/books/${id}/${job.kind === "analyse" ? "text" : "make"}`}
          className={styles.job}
        >
          <span>{describeJob(job)}</span>
          <Progress label={describeJob(job)} value={fractionDone(job)} />
        </Link>
      )}
      {section !== "listen" && <NowPlaying listenPath={`/books/${id}/listen`} />}
      <nav aria-label="Main" className={styles.main}>
        <Link href="/" aria-label="Library">
          <LibraryBig aria-hidden />
          <span>Library</span>
        </Link>
        <Link href="/settings" aria-label="Settings">
          <Settings aria-hidden />
          <span>Settings</span>
        </Link>
      </nav>
    </header>
  );
}
