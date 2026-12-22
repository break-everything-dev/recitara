import { useMutation } from "@tanstack/react-query";
import { type SubmitEvent, useRef, useState } from "react";

import { api, at } from "@/api/client";
import type { Job, Question } from "@/api/types";
import { Button } from "@/components/Button";
import { CopyButton } from "@/components/CopyButton";
import { TextArea } from "@/components/Fields";
import { Problem } from "@/components/States";
import { count } from "@/model/format";

import styles from "./QuestionDesk.module.css";

interface QuestionDeskProps {
  job: Job;
  question: Question;
}

/**
 * The first reading without a key: the user carries each question to a chat they already
 * have, and the answer back.
 */
export function QuestionDesk({ job, question }: QuestionDeskProps) {
  const answerField = useRef<HTMLFormElement>(null);
  const [answer, setAnswer] = useState("");
  const [answered, setAnswered] = useState("");
  const send = useMutation({
    mutationFn: (text: string) => api.post<Job>(at`/jobs/${job.id}/answer`, { text }),
    onSuccess: () => {
      setAnswer("");
      setAnswered(question.text);
    },
  });
  // Until the next question arrives, this one has been answered already.
  const checking = send.isPending || (answered === question.text && !send.error);
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    if (answer.trim()) send.mutate(answer);
  };
  const words = question.text.split(/\s+/).length;

  return (
    <section className={styles.desk} aria-labelledby="question">
      <header>
        <h2 id="question">Question {question.number} is ready for you</h2>
        <p>
          Your chat finds out who speaks and how. Recitara asks, you carry the question there and
          the answer back.
        </p>
      </header>
      <div className={styles.columns}>
        <div className={styles.step}>
          <h3>Take the question to your chat</h3>
          <p>Open a new conversation, paste the question and send it.</p>
          <CopyButton
            key={question.text}
            text={question.text}
            look="solid"
            onCopied={() => answerField.current?.querySelector("textarea")?.focus()}
          >
            Copy the question
          </CopyButton>
          <details>
            <summary>Read it first, {count(words, "word")}</summary>
            <pre>{question.text}</pre>
          </details>
        </div>
        <form ref={answerField} className={styles.step} onSubmit={submit}>
          <h3>Bring the whole answer back</h3>
          <TextArea
            label="Paste the answer here"
            rows={7}
            spellCheck={false}
            value={answer}
            disabled={checking}
            onChange={(event) => setAnswer(event.target.value)}
          />
          {send.error && <Problem title="The answer did not arrive">{send.error.message}</Problem>}
          <div className={styles.end}>
            <Button type="submit" look="go" busy={checking} disabled={!answer.trim()}>
              {checking ? "Checking the answer…" : "Hand in the answer"}
            </Button>
            <p role="status">
              {checking
                ? "The next question comes in a moment."
                : "Then the next question comes, until the whole book has been read. If an answer cannot be used, the next question says why."}
            </p>
          </div>
        </form>
      </div>
      <p className={styles.small}>
        You can stop whenever you like: answers are kept, and the reading goes on from there. If you
        prefer files, save the answer as <code>{question.answer_file}</code>.
      </p>
    </section>
  );
}
