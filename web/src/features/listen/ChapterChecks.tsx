import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Mic } from "lucide-react";
import { Link } from "wouter";

import { api, at } from "@/api/client";
import { startJob } from "@/api/jobs";
import { showAtOnce } from "@/api/optimistic";
import { queries } from "@/api/queries";
import type { ChapterReport, Character, ClipReport, Segment } from "@/api/types";
import { Button } from "@/components/Button";
import { count, formatClock } from "@/model/format";
import { isActive } from "@/model/jobProgress";
import { describeProblem, linesToHear, wasChecked } from "@/model/report";
import { typeset } from "@/model/typeset";
import { useBook } from "@/shell/BookContext";
import { notify, notifyProblem } from "@/components/noticeStore";

import styles from "./ChapterChecks.module.css";

/** Start a moment early, so that the line does not begin in the middle of a breath. */
const RUN_UP_S = 0.6;

interface ChapterChecksProps {
  report: ChapterReport;
  characters: Character[];
  onPlayFrom: (time: number) => void;
}

/** What the comparison with the text found, line by line, and what you can do about it. */
export function ChapterChecks({ report, characters, onPlayFrom }: ChapterChecksProps) {
  const lines = linesToHear(report);
  return (
    <section aria-labelledby="checks" className={styles.checks}>
      <h2 id="checks">Compared with the book</h2>
      <p className={styles.soft}>{summary(report, lines.length)}</p>
      {report.remarks.map((remark) => (
        <p key={remark} className={styles.soft}>
          {remark}
        </p>
      ))}
      <ul>
        {lines.map((clip) => (
          <Finding
            key={clip.utterance_id}
            clip={clip}
            chapter={report.chapter}
            speaker={characters.find((c) => c.id === clip.speaker)?.name ?? "Narrator"}
            onPlay={() => onPlayFrom(Math.max(0, clip.start_s - RUN_UP_S))}
          />
        ))}
      </ul>
      <RecordAgain chapter={report.chapter} />
    </section>
  );
}

function summary(report: ChapterReport, problems: number): string {
  if (!wasChecked(report)) return "This recording was not compared with the text.";
  const total = report.clips.length;
  if (problems === 0) {
    const accepted = report.clips.filter((clip) => clip.accepted).length;
    return accepted > 0
      ? `We listened to all ${count(total, "line")}. You found the doubtful ones fine.`
      : `We listened to all ${count(total, "line")}. Every word is there.`;
  }
  return `We listened to all ${count(total, "line")}. ${count(problems, "line needs", "lines need")} your ear.`;
}

interface FindingProps {
  clip: ClipReport;
  chapter: number;
  speaker: string;
  onPlay: () => void;
}

function Finding({ clip, chapter, speaker, onPlay }: FindingProps) {
  const { id } = useBook();
  return (
    <li className={styles.finding}>
      <p className={styles.where}>
        <strong>{speaker}</strong>
        <span>{formatClock(clip.start_s)}</span>
      </p>
      <blockquote>{typeset(clip.expected)}</blockquote>
      <p>{describeProblem(clip)}</p>
      <div className={styles.actions}>
        <Button size="small" look="go" onClick={onPlay}>
          Hear it
        </Button>
        <SoundsFine clip={clip} chapter={chapter} speaker={speaker} />
        <RecordLineAgain chapter={chapter} line={clip.segment_ids[0]} />
        <Link href={`/books/${id}/script/${chapter + 1}?line=${clip.segment_ids[0] ?? ""}`}>
          Change how it is said
        </Link>
      </div>
    </li>
  );
}

/** Settles a remark: a person has listened, and that counts more than the check. */
function SoundsFine({ clip, chapter, speaker }: Omit<FindingProps, "onPlay">) {
  const { id } = useBook();
  const client = useQueryClient();
  const { queryKey } = queries.report(id, chapter);
  const mark = useMutation({
    mutationFn: (accepted: boolean) =>
      api.post<ChapterReport>(at`/projects/${id}/reports/${chapter}/accept`, {
        utterance_id: clip.utterance_id,
        accepted,
      }),
    onMutate: (accepted) =>
      showAtOnce<ChapterReport>(client, queryKey, (report) => ({
        ...report,
        clips: report.clips.map((c) =>
          c.utterance_id === clip.utterance_id ? { ...c, accepted } : c,
        ),
      })),
    onError: (error) => {
      notifyProblem(error);
      void client.invalidateQueries({ queryKey });
    },
    onSuccess: (report) => {
      client.setQueryData(queryKey, report);
      void client.invalidateQueries({ queryKey: queries.chapters(id).queryKey });
      void client.invalidateQueries({ queryKey: queries.project(id).queryKey });
    },
  });
  const accept = () => {
    mark.mutate(true);
    notify(`The line of ${speaker} sounds fine. It will not be mentioned again.`, {
      label: "Undo",
      run: () => mark.mutate(false),
    });
  };
  return (
    <Button size="small" icon={<Check aria-hidden />} onClick={accept}>
      Sounds fine
    </Button>
  );
}

/** Has one line spoken afresh. The rest of the chapter is put together from what is there. */
function RecordLineAgain({ chapter, line }: { chapter: number; line: string | undefined }) {
  const { id, job } = useBook();
  const client = useQueryClient();
  const again = useMutation({
    mutationFn: async () => {
      await api.post<Segment>(at`/projects/${id}/script/${chapter}/segments/${line ?? ""}/retake`);
      await startJob(client, id, "render", { chapters: [chapter] });
    },
    onSuccess: () => notify("Recording this line again. You can go on listening."),
    onError: notifyProblem,
  });
  if (!line) return null;
  return (
    <Button
      size="small"
      busy={again.isPending}
      disabled={job !== null && isActive(job)}
      onClick={() => again.mutate()}
    >
      Record it again
    </Button>
  );
}

/** Has every line of the chapter spoken afresh, without reusing any of the old takes. */
function RecordAgain({ chapter }: { chapter: number }) {
  const { id, job } = useBook();
  const client = useQueryClient();
  const again = useMutation({
    mutationFn: () => startJob(client, id, "render", { chapters: [chapter], force: true }),
    onSuccess: () => notify("Recording this chapter again. You can go on listening."),
    onError: notifyProblem,
  });
  return (
    <div className={styles.again}>
      <Button
        size="small"
        icon={<Mic aria-hidden />}
        busy={again.isPending}
        disabled={job !== null && isActive(job)}
        onClick={() => again.mutate()}
      >
        Record this chapter again
      </Button>
      <p className={styles.soft}>
        Speaks every line afresh. If you change a line in the script, only that line is recorded.
      </p>
    </div>
  );
}
