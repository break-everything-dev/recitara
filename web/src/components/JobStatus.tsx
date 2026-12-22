import { useMutation } from "@tanstack/react-query";
import { Square } from "lucide-react";
import { useEffect, useState } from "react";

import { cancelJob } from "@/api/jobs";
import type { Job } from "@/api/types";
import {
  describeJob,
  describeTimeLeft,
  fractionDone,
  isActive,
  secondsLeft,
} from "@/model/jobProgress";
import { notifyProblem } from "@/shell/noticeStore";

import { Button } from "./Button";
import styles from "./JobStatus.module.css";
import { Progress } from "./Progress";
import { Problem } from "./States";

/** The current time, renewed every few seconds while something depends on it. */
export function useNow(running: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setNow(Date.now()), 5000);
    return () => clearInterval(timer);
  }, [running]);
  return now;
}

interface JobStatusProps {
  job: Job;
  /** What is being worked on right now, e.g. "Chapter 3: who is speaking". */
  detail?: string;
}

/** A running job: what it does, how far it is, how long it will take, and a way to stop it. */
export function JobStatus({ job, detail }: JobStatusProps) {
  const now = useNow(isActive(job));
  const stop = useMutation({ mutationFn: () => cancelJob(job.id), onError: notifyProblem });
  if (job.state === "failed") return <Problem title="It stopped">{describeJob(job)}</Problem>;
  if (!isActive(job)) return null;

  const fraction = fractionDone(job);
  const percent = Math.floor(fraction * 100);
  const timeLeft = describeTimeLeft(secondsLeft(job, now));
  const unknown = job.state === "queued" || job.total === 0;
  return (
    <div className={styles.status}>
      <div className={styles.head}>
        <p className={styles.title}>{describeJob(job)}</p>
        <p className={styles.numbers}>
          {!unknown && <span>{percent} %</span>}
          {timeLeft && <span>{timeLeft}</span>}
        </p>
      </div>
      <Progress label={describeJob(job)} value={unknown ? null : fraction} />
      <div className={styles.foot}>
        <p>{detail ?? job.message}</p>
        <Button
          size="small"
          icon={<Square aria-hidden />}
          busy={stop.isPending || stop.isSuccess}
          onClick={() => stop.mutate()}
        >
          {stop.isSuccess ? "Stopping…" : "Stop"}
        </Button>
      </div>
      {/* Tenths are often enough for a voice; the bar shows the rest. */}
      <p className="visually-hidden" aria-live="polite">
        {describeJob(job)}
        {!unknown && `, ${Math.floor(percent / 10) * 10} per cent`}
      </p>
    </div>
  );
}
