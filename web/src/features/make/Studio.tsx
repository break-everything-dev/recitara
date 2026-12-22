import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { queries } from "@/api/queries";
import type { Job } from "@/api/types";
import { JobStatus } from "@/components/JobStatus";
import { describeDelivery } from "@/model/delivery";
import { capitalise, chapterName } from "@/model/format";
import { liveLine } from "@/model/liveLine";
import { typeset } from "@/model/typeset";
import { assignColours, voiceStyle } from "@/model/voiceColour";
import { useBook } from "@/shell/BookContext";

import styles from "./Studio.module.css";

/** While the book is being recorded: the line that is spoken right now, and how far we are. */
export function Studio({ job }: { job: Job }) {
  const { id, chapters } = useBook();
  const index = job.chapter ?? -1;
  const known = { enabled: index >= 0 };
  const chapter = useQuery({ ...queries.chapter(id, index), ...known });
  const script = useQuery({ ...queries.script(id, index), ...known });
  const cast = useQuery(queries.cast(id));
  const characters = cast.data?.characters;
  const colours = useMemo(() => assignColours(characters ?? []), [characters]);

  const live = liveLine(job.line, chapter.data, script.data);
  const speaker = characters?.find((c) => c.id === live?.segment?.speaker);
  const colour = speaker && colours.get(speaker.id);
  const how = live?.segment ? describeDelivery(live.segment.delivery) : "";
  const info = chapters.find((c) => c.index === index);

  return (
    <section className={styles.studio} aria-label="Recording">
      <div className={styles.page}>
        {live ? (
          <>
            <p className={`${styles.speaker} ${colour ? "voice" : ""}`} style={voiceStyle(colour)}>
              {speaker?.name ?? "Narrator"}
              {how && <span>, {how}</span>}
            </p>
            {/* The words change every few seconds; read out, they would drown the page. */}
            <p
              key={live.text}
              aria-hidden
              className={`${styles.words} ${colour ? `voice ${styles.voiced}` : ""}`}
              style={voiceStyle(colour)}
            >
              <span>{typeset(live.text)}</span>
            </p>
          </>
        ) : (
          <p className={styles.speaker}>{capitalise(job.message || "Getting the voices ready")}</p>
        )}
      </div>
      <JobStatus job={job} {...(info ? { detail: chapterName(info.title, info.index) } : {})} />
    </section>
  );
}
