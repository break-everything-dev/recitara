import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, Redirect } from "wouter";

import { useProjectJob } from "@/api/jobs";
import { queries } from "@/api/queries";
import { bindingStyle } from "@/components/Cover";
import { Loaded, Problem } from "@/components/States";
import { CastPage } from "@/features/cast/CastPage";
import { ListenPage } from "@/features/listen/ListenPage";
import { MakePage } from "@/features/make/MakePage";
import { ScriptPage } from "@/features/script/ScriptPage";
import { TextPage } from "@/features/text/TextPage";
import type { Section } from "@/model/nextStep";

import { BookProvider } from "./BookContext";
import styles from "./BookPages.module.css";
import { Spine } from "./Spine";

const PAGES: Record<Section, (props: { part: string | undefined }) => React.ReactNode> = {
  text: () => <TextPage />,
  cast: ({ part }) => <CastPage selected={part} />,
  script: ({ part }) => <ScriptPage chapter={part} />,
  make: () => <MakePage />,
  listen: ({ part }) => <ListenPage chapter={part} />,
};

const isSection = (value: string | undefined): value is Section =>
  value !== undefined && value in PAGES;

interface BookPagesProps {
  id: string;
  section: string | undefined;
  part: string | undefined;
}

export function BookPages({ id, section, part }: BookPagesProps) {
  const project = useQuery(queries.project(id));
  const chapters = useQuery(queries.chapters(id));
  const job = useProjectJob(id);
  const title = project.data?.metadata.title;

  useEffect(() => {
    document.title = title ? `${title} – Recitara` : "Recitara";
    return () => {
      document.title = "Recitara";
    };
  }, [title]);

  if (!isSection(section)) return <Redirect to={`/books/${id}/text`} replace />;
  if (project.error && !project.data) {
    return (
      <main className={styles.lost}>
        <Problem title="This book cannot be opened" retry={() => void project.refetch()}>
          {project.error.message} <Link href="/">Back to the library</Link>
        </Problem>
      </main>
    );
  }
  const Page = PAGES[section];
  return (
    <div className={styles.workspace} style={title ? bindingStyle(title) : {}}>
      <a href="#page" className="visually-hidden">
        Skip to the page
      </a>
      <Loaded query={project} what="the book">
        {(detail) => (
          <Loaded query={chapters} what="the chapters">
            {(list) => (
              <BookProvider value={{ id, project: detail, chapters: list, job }}>
                <Spine section={section} />
                <main id="page" tabIndex={-1} className={styles.page}>
                  <Page part={part} />
                </main>
              </BookProvider>
            )}
          </Loaded>
        )}
      </Loaded>
    </div>
  );
}
