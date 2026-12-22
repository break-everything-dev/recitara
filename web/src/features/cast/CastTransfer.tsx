import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download, Upload } from "lucide-react";
import { useRef } from "react";

import { api, at } from "@/api/client";
import type { Cast, MergeAction, MergeReport } from "@/api/types";
import { Dialog } from "@/components/Dialog";
import { count } from "@/model/format";
import { useBook } from "@/shell/BookContext";
import { notifyProblem } from "@/components/noticeStore";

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
  const input = useRef<HTMLInputElement>(null);
  const client = useQueryClient();
  const bring = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api.upload<MergeReport>("POST", at`/projects/${id}/cast/import`, form);
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["project", id] }),
    onError: notifyProblem,
  });
  return (
    <div className={styles.transfer}>
      <Button
        size="small"
        look="quiet"
        icon={<Upload aria-hidden />}
        busy={bring.isPending}
        onClick={() => input.current?.click()}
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
      <input
        ref={input}
        hidden
        type="file"
        accept=".zip,.json"
        aria-label="Cast file"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) bring.mutate(file);
          event.target.value = "";
        }}
      />
      <Dialog
        title="Voices from the other book"
        open={bring.data !== undefined}
        onClose={() => bring.reset()}
      >
        {bring.data && <Report report={bring.data} />}
      </Dialog>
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
