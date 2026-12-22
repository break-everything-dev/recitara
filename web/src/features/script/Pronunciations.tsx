import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MicVocal, X } from "lucide-react";
import { type SubmitEvent, useState } from "react";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { Pronunciations as Entries } from "@/api/types";
import { Button, IconButton } from "@/components/Button";
import { Dialog } from "@/components/Dialog";
import { TextField } from "@/components/Fields";
import { formText } from "@/components/formText";
import { Loaded } from "@/components/States";
import { useBook } from "@/shell/BookContext";
import { notifyProblem } from "@/components/noticeStore";

import styles from "./Pronunciations.module.css";

/** How names and rare words are said. The page keeps its spelling; only the ear notices. */
export function Pronunciations() {
  const { id } = useBook();
  const [open, setOpen] = useState(false);
  const entries = useQuery({ ...queries.pronunciations(id), enabled: open });
  return (
    <>
      <Button
        size="small"
        look="quiet"
        icon={<MicVocal aria-hidden />}
        aria-label="Pronunciation"
        className={styles.trigger}
        onClick={() => setOpen(true)}
      >
        Pronunciation
      </Button>
      <Dialog title="How words are said" open={open} onClose={() => setOpen(false)}>
        <p>
          If a name sounds wrong, write it the way it should sound. The text of the book does not
          change.
        </p>
        <Loaded query={entries} what="the list">
          {({ entries: known }) => <EntryList known={known} />}
        </Loaded>
      </Dialog>
    </>
  );
}

function EntryList({ known }: { known: Entries["entries"] }) {
  const { id } = useBook();
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (entries: Entries["entries"]) =>
      api.put<Entries>(at`/projects/${id}/pronunciations`, { entries }),
    onSuccess: (saved) => {
      client.setQueryData(queries.pronunciations(id).queryKey, saved);
      void client.invalidateQueries({ queryKey: queries.project(id).queryKey });
    },
    onError: notifyProblem,
  });

  const add = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const written = formText(form, "written");
    const spoken = formText(form, "spoken");
    if (!written || !spoken) return;
    save.mutate({ ...known, [written]: spoken }, { onSuccess: () => form.reset() });
  };

  return (
    <>
      <ul className={styles.entries}>
        {Object.entries(known).map(([written, spoken]) => (
          <li key={written}>
            <span>
              <strong>{written}</strong> sounds like “{spoken}”
            </span>
            <IconButton
              label={`Forget ${written}`}
              icon={<X aria-hidden />}
              onClick={() =>
                save.mutate(
                  Object.fromEntries(Object.entries(known).filter(([w]) => w !== written)),
                )
              }
            />
          </li>
        ))}
      </ul>
      <form className={styles.add} onSubmit={add}>
        <TextField label="In the book" name="written" required placeholder="Canterville" />
        <TextField label="Sounds like" name="spoken" required placeholder="Can-ter-vill" />
        <Button type="submit" look="solid" busy={save.isPending}>
          Add
        </Button>
      </form>
    </>
  );
}
