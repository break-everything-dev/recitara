import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil } from "lucide-react";
import { type SubmitEvent, useRef, useState } from "react";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { BookMetadata, ProjectDetail } from "@/api/types";
import { Button } from "@/components/Button";
import { Dialog } from "@/components/Dialog";
import { TextField } from "@/components/Fields";
import { useBook } from "@/shell/BookContext";
import { notify, notifyProblem } from "@/components/noticeStore";

import styles from "./TextPage.module.css";

type Editable = Pick<BookMetadata, "title" | "author" | "translator" | "year" | "series">;

const FIELDS: [keyof Editable, string][] = [
  ["title", "Title"],
  ["author", "Author"],
  ["translator", "Translator"],
  ["year", "Year"],
  ["series", "Series"],
];

/** Title, author and cover: what will be written into the audio files. */
export function BookDetails() {
  const { id, project } = useBook();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<BookMetadata>(project.metadata);
  const cover = useRef<HTMLInputElement>(null);
  const client = useQueryClient();

  const save = useMutation({
    mutationFn: async () => {
      const file = cover.current?.files?.[0];
      if (file) {
        const form = new FormData();
        form.append("file", file);
        await api.upload("PUT", at`/projects/${id}/cover`, form);
      }
      return api.patch<ProjectDetail>(at`/projects/${id}`, { metadata: draft });
    },
    onSuccess: (updated) => {
      client.setQueryData(queries.project(id).queryKey, updated);
      void client.invalidateQueries({ queryKey: queries.projects().queryKey });
      setOpen(false);
      notify("Details saved.");
    },
    onError: notifyProblem,
  });

  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    save.mutate();
  };

  return (
    <>
      <Button size="small" look="quiet" icon={<Pencil aria-hidden />} onClick={() => setOpen(true)}>
        Edit title, author and cover
      </Button>
      <Dialog title="About this book" open={open} onClose={() => setOpen(false)}>
        <form className={styles.details} onSubmit={submit}>
          {FIELDS.map(([key, label]) => (
            <TextField
              key={key}
              label={label}
              required={key === "title"}
              value={draft[key]}
              onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
            />
          ))}
          <label className={styles.coverField}>
            <span>Cover picture</span>
            <input ref={cover} type="file" accept="image/jpeg,image/png" />
          </label>
          <div className={styles.formEnd}>
            <Button type="submit" look="solid" busy={save.isPending}>
              Save details
            </Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
