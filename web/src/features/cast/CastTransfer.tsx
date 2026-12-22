import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { Cast, MergeAction, MergeReport, ProjectSummary } from "@/api/types";
import { Cover } from "@/components/Cover";
import { Dialog } from "@/components/Dialog";
import { Loaded, Problem } from "@/components/States";
import { count } from "@/model/format";
import { useBook } from "@/shell/BookContext";

import { Button } from "@/components/Button";
import styles from "./CastTransfer.module.css";

const ACTIONS: Record<MergeAction, string> = {
  reused: "keeps the voice from the other book",
  new_voice: "is known, but gets a new voice as you asked",
  added: "is new here and was added",
  kept: "was not in the other book and stays as they were",
};

/** Hands the cast on to the next book of a series, or takes over an earlier one. */
export function CastTransfer({ cast }: { cast: Cast }) {
  const { id } = useBook();
  const [choosing, setChoosing] = useState(false);
  const client = useQueryClient();
  const bring = useMutation({
    mutationFn: (source: File | ProjectSummary) => {
      if (!(source instanceof File)) {
        const path = at`/projects/${id}/cast/import-from`;
        return api.post<MergeReport>(path, { project_id: source.id });
      }
      const form = new FormData();
      form.append("file", source);
      return api.upload<MergeReport>("POST", at`/projects/${id}/cast/import`, form);
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["project", id] }),
  });
  const close = () => {
    setChoosing(false);
    bring.reset();
  };
  return (
    <div className={styles.transfer}>
      <Button
        size="small"
        look="quiet"
        icon={<Upload aria-hidden />}
        onClick={() => setChoosing(true)}
      >
        Bring voices from another book
      </Button>
      <a
        href={`/api${at`/projects/${id}/cast/export`}`}
        download={`${cast.title}.cast.zip`}
        className={styles.save}
      >
        <Download aria-hidden />
        Save this cast
      </a>
      <Dialog
        title={bring.data ? "Voices from the other book" : "Bring voices from another book"}
        open={choosing}
        onClose={close}
      >
        {bring.data ? (
          <Report report={bring.data} />
        ) : (
          <Sources
            busy={bring.isPending}
            problem={bring.error?.message ?? ""}
            onChoose={(source) => bring.mutate(source)}
          />
        )}
      </Dialog>
    </div>
  );
}

interface SourcesProps {
  busy: boolean;
  problem: string;
  onChoose: (source: File | ProjectSummary) => void;
}

/** The books that have a cast to give: those in the library first, then a file. */
function Sources({ busy, problem, onChoose }: SourcesProps) {
  const { id } = useBook();
  const input = useRef<HTMLInputElement>(null);
  const projects = useQuery(queries.projects());
  return (
    <div className={styles.sources}>
      <p>
        People who are in both books keep the voice they have there. For somebody whose voice should
        not be used again, say so in the other book first.
      </p>
      {problem && <Problem title="The voices could not be brought here">{problem}</Problem>}
      <Loaded query={projects} what="your books">
        {(books) => {
          const others = books.filter((b) => b.id !== id && !b.problem && b.stages.analysed.done);
          return others.length > 0 ? (
            <ul>
              {others.map((book) => (
                <li key={book.id}>
                  <button type="button" disabled={busy} onClick={() => onChoose(book)}>
                    <Cover book={book} />
                    <span>
                      <strong>{book.title}</strong>
                      {book.author && <span>{book.author}</span>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p>No other book in your library has a cast yet.</p>
          );
        }}
      </Loaded>
      <div>
        <Button busy={busy} onClick={() => input.current?.click()}>
          Take them from a file
        </Button>
      </div>
      <input
        ref={input}
        hidden
        type="file"
        accept=".zip,.json"
        aria-label="Cast file"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onChoose(file);
          event.target.value = "";
        }}
      />
    </div>
  );
}

function Report({ report }: { report: MergeReport }) {
  const reused = report.entries.filter((entry) => entry.action === "reused").length;
  return (
    <>
      <p>
        {reused > 0
          ? `${count(reused, "voice")} from the other book will be heard again.`
          : "Nobody in this book was recognised from the other one."}
      </p>
      <ul className={styles.report}>
        {report.entries.map((entry) => (
          <li key={entry.character_id}>
            <strong>{entry.name}</strong> {ACTIONS[entry.action]}
            {entry.matched_with &&
              entry.matched_with !== entry.name &&
              ` (there: ${entry.matched_with})`}
            .{entry.note && ` ${entry.note}`}
          </li>
        ))}
      </ul>
    </>
  );
}
