import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { Link } from "wouter";

import { queries } from "@/api/queries";
import { Empty, Loaded } from "@/components/States";
import { assignColours } from "@/model/voiceColour";
import { useBook } from "@/shell/BookContext";

import { ScriptEditor } from "./ScriptEditor";
import styles from "./ScriptPage.module.css";

/** One chapter of the script. In the address, chapters are counted from one. */
export function ScriptPage({ chapter: number }: { chapter: string | undefined }) {
  const { id, project, chapters } = useBook();
  const asked = chapters.find((c) => c.index === Number(number) - 1);
  const current = asked ?? chapters.find((c) => !c.excluded && c.has_script) ?? chapters[0];
  if (!current || !project.stages.analysed.done) {
    return (
      <div className={styles.empty}>
        <Empty
          title="The script is still blank"
          action={
            <Link href={`/books/${id}/text`} className={styles.go}>
              Go to the first reading
            </Link>
          }
        >
          After the first reading you see here who says what, how they say it, and what can be heard
          around them.
        </Empty>
      </div>
    );
  }
  return <Chapter key={current.index} index={current.index} />;
}

function Chapter({ index }: { index: number }) {
  const { id } = useBook();
  const chapter = useQuery(queries.chapter(id, index));
  const script = useQuery(queries.script(id, index));
  const cast = useQuery(queries.cast(id));
  const characters = cast.data?.characters;
  const colours = useMemo(() => assignColours(characters ?? []), [characters]);
  return (
    <Loaded query={chapter} what="the chapter">
      {(text) => (
        <Loaded query={script} what="the script">
          {(lines) => (
            <Loaded query={cast} what="the cast">
              {(company) => (
                <ScriptEditor chapter={text} script={lines} cast={company} colours={colours} />
              )}
            </Loaded>
          )}
        </Loaded>
      )}
    </Loaded>
  );
}
