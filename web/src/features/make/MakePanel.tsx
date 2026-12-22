import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleCheck, CircleDashed, RotateCw } from "lucide-react";
import { Link } from "wouter";

import { chapterTrack } from "@/audio/chapterTrack";
import { startJob } from "@/api/jobs";
import { queries } from "@/api/queries";
import type { ChapterInfo, EngineEntry, ProductionSettings } from "@/api/types";
import { Button } from "@/components/Button";
import { JobOutcome } from "@/components/JobOutcome";
import { PlayButton } from "@/components/PlayButton";
import { Problem } from "@/components/States";
import { automaticEngine } from "@/model/engines";
import { chapterName, count, estimateLength, formatLength } from "@/model/format";
import { useBook } from "@/shell/BookContext";

import styles from "./MakePanel.module.css";

/** What will happen, said in one breath, and the button that makes it happen. */
export function MakePanel({ recording }: { recording: boolean }) {
  const { id, project, chapters, job } = useBook();
  const client = useQueryClient();
  const engines = useQuery(queries.engines());
  const make = useMutation({ mutationFn: () => startJob(client, id, "render") });

  const included = chapters.filter((c) => !c.excluded);
  const pending = included.filter((c) => !c.has_audio || c.stale);
  const onlyMixing = pending.length > 0 && pending.every((c) => c.remix_only);
  const words = pending.reduce((sum, chapter) => sum + chapter.words, 0);
  const toCheck = included.reduce((sum, chapter) => sum + chapter.lines_to_check, 0);
  const stopped = job?.kind === "render" && job.state === "failed" ? job : null;

  return (
    <aside className={styles.panel}>
      {!recording && (
        <>
          <div className={styles.news}>
            {job?.kind === "render" && <JobOutcome job={job} />}
            {stopped && <Problem title="The last recording stopped">{stopped.error}</Problem>}
            {make.error && <Problem title="It did not start">{make.error.message}</Problem>}
          </div>
          <div className={styles.action} data-bottom-bar>
            {pending.length > 0 ? (
              <>
                <p className={styles.summary}>
                  {onlyMixing
                    ? `${count(pending.length, "chapter")} will be put together again. Nothing is spoken anew, so it takes a moment only.`
                    : `${count(pending.length, "chapter")}, about ${formatLength(estimateLength(words))}, ${inWords(project.settings, engines.data)}.`}
                </p>
                <Button look="go" size="large" busy={make.isPending} onClick={() => make.mutate()}>
                  {onlyMixing
                    ? "Put it together again"
                    : pending.length === included.length
                      ? "Make the audiobook"
                      : "Record the rest"}
                </Button>
              </>
            ) : (
              <>
                <p className={styles.summary}>Every chapter is recorded.</p>
                <Link href={`/books/${id}/listen`} className={styles.listen}>
                  Listen to it
                </Link>
              </>
            )}
          </div>
          {pending.length > 0 && toCheck > 0 && (
            <p className={styles.soft}>
              {count(toCheck, "line")} may have the wrong voice.{" "}
              <Link href={`/books/${id}/script`}>Check {toCheck === 1 ? "it" : "them"} first</Link>,
              or do it later: only what you change is recorded again.
            </p>
          )}
        </>
      )}
      <section aria-labelledby="progress">
        <h2 id="progress">Chapters</h2>
        <ul className={styles.chapters}>
          {included.map((chapter) => (
            <ChapterState
              key={chapter.index}
              chapter={chapter}
              live={recording && job?.chapter === chapter.index}
            />
          ))}
        </ul>
      </section>
    </aside>
  );
}

/** "full cast, dramatic, with background sounds, spoken by Kokoro" */
function inWords(settings: ProductionSettings, engines: EngineEntry[] = []): string {
  const engine =
    settings.engine === "auto"
      ? automaticEngine(engines)
      : engines.find((e) => e.info.id === settings.engine);
  return [
    settings.cast_mode === "full_cast" ? "full cast" : "single reader",
    settings.reading_style,
    settings.soundscape.enabled ? "with background sounds" : "without background sounds",
    ...(engine ? [`spoken by ${engine.info.name}`] : []),
  ].join(", ");
}

function ChapterState({ chapter, live }: { chapter: ChapterInfo; live: boolean }) {
  const { id, chapters } = useBook();
  const name = chapterName(chapter.title, chapter.index);
  const done = chapter.has_audio && !chapter.stale;
  const Symbol = live ? undefined : done ? CircleCheck : chapter.stale ? RotateCw : CircleDashed;
  return (
    <li data-live={live || undefined}>
      {Symbol ? (
        <Symbol aria-hidden className={done ? styles.done : undefined} />
      ) : (
        <span className={styles.lamp} aria-hidden />
      )}
      <span className={styles.name}>{name}</span>
      <span className={styles.soft}>
        {live
          ? "recording now"
          : chapter.stale && chapter.has_audio
            ? chapter.remix_only
              ? "to put together again"
              : "changed since"
            : done && chapter.duration_s
              ? formatLength(chapter.duration_s)
              : ""}
      </span>
      {chapter.has_audio && !live && (
        <PlayButton size="small" what={name} track={chapterTrack(id, chapter, chapters)} />
      )}
    </li>
  );
}
