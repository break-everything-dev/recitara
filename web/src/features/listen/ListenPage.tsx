import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef } from "react";
import { Link, useLocation } from "wouter";

import { playback, usePlayback } from "@/audio/playback";
import { chapterTrack, chapterTrackId } from "@/audio/chapterTrack";
import { queries } from "@/api/queries";
import type { ChapterInfo } from "@/api/types";
import { Empty, Loaded } from "@/components/States";
import { assignColours } from "@/model/voiceColour";
import { useBook } from "@/shell/BookContext";

import { ChapterChecks } from "./ChapterChecks";
import { ExportFiles } from "./ExportFiles";
import { FollowAlong } from "./FollowAlong";
import styles from "./ListenPage.module.css";
import { ListenChapters } from "./ListenChapters";
import { Transport } from "./Transport";

/** The player, the text that follows it, and what should be listened to with care. */
export function ListenPage({ chapter: number }: { chapter: string | undefined }) {
  const { id, chapters } = useBook();
  const { id: playing } = usePlayback();
  const recorded = chapters.filter((c) => c.has_audio && !c.excluded);
  const asked = recorded.find((c) => c.index === Number(number) - 1);
  const heard = recorded.find((c) => chapterTrackId(id, c.index) === playing);
  const current = asked ?? heard ?? recorded[0];
  if (!current) {
    return (
      <div className={styles.empty}>
        <Empty
          title="Nothing to hear yet"
          action={
            <Link href={`/books/${id}/make`} className={styles.go}>
              Go to the recording
            </Link>
          }
        >
          Every chapter can be played here as soon as it is recorded, while the others are still in
          the making.
        </Empty>
      </div>
    );
  }
  return <Player current={current} heard={heard} recorded={recorded} />;
}

interface PlayerProps {
  current: ChapterInfo;
  heard: ChapterInfo | undefined;
  recorded: ChapterInfo[];
}

function Player({ current, heard, recorded }: PlayerProps) {
  const { id } = useBook();
  const [, navigate] = useLocation();
  const timeline = useQuery(queries.timeline(id, current.index));
  const report = useQuery(queries.report(id, current.index));
  const chapter = useQuery(queries.chapter(id, current.index));
  const script = useQuery(queries.script(id, current.index));
  const cast = useQuery(queries.cast(id));
  const characters = cast.data?.characters;
  const colours = useMemo(() => assignColours(characters ?? []), [characters]);
  const track = chapterTrack(id, current, recorded);

  // When the player moves on to the next chapter, so does the page.
  const before = useRef(heard?.index);
  useEffect(() => {
    if (heard && before.current === current.index && heard.index !== current.index) {
      navigate(`/books/${id}/listen/${heard.index + 1}`, { replace: true });
    }
    before.current = heard?.index;
  }, [id, heard, current.index, navigate]);

  const playFrom = (time: number) => {
    if (playback.snapshot().id === track.id) {
      playback.seek(time);
      if (playback.snapshot().status === "paused") playback.toggle(track);
    } else void playback.play(track, time);
  };

  return (
    <div className={styles.page}>
      <div className={styles.layout}>
        <ListenChapters chapters={recorded} current={current.index} />
        <article className={styles.sheet}>
          <Loaded query={chapter} what="the text">
            {(text) => (
              <Loaded query={script} what="the script">
                {(lines) => (
                  <FollowAlong
                    chapter={text}
                    script={lines}
                    colours={colours}
                    trackId={track.id}
                    timeline={timeline.data ?? []}
                    onPlayFrom={playFrom}
                  />
                )}
              </Loaded>
            )}
          </Loaded>
        </article>
        <aside className={styles.side}>
          <Loaded query={report} what="the check">
            {(found) => (
              <ChapterChecks report={found} characters={characters ?? []} onPlayFrom={playFrom} />
            )}
          </Loaded>
          <ExportFiles />
        </aside>
      </div>
      <Transport
        track={track}
        duration={current.duration_s ?? 0}
        report={report.data}
        onSeek={playFrom}
      />
    </div>
  );
}
