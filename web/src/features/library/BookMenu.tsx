import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useState } from "react";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { ProjectSummary } from "@/api/types";
import { Button, IconButton } from "@/components/Button";
import { Dialog } from "@/components/Dialog";
import { notify, notifyProblem } from "@/components/noticeStore";

import styles from "./BookMenu.module.css";

/** Lets go of a book, after asking. */
export function BookMenu({ book }: { book: ProjectSummary }) {
  const [asking, setAsking] = useState(false);
  const client = useQueryClient();
  const remove = useMutation({
    mutationFn: () => api.delete(at`/projects/${book.id}`),
    onSuccess: async () => {
      setAsking(false);
      notify(`“${book.title}” is in the trash folder.`);
      await client.invalidateQueries({ queryKey: queries.projects().queryKey });
    },
    onError: notifyProblem,
  });
  return (
    <>
      <IconButton
        label={`Move “${book.title}” to the trash`}
        icon={<Trash2 aria-hidden />}
        className={styles.trigger}
        onClick={() => setAsking(true)}
      />
      <Dialog title="Move to the trash?" open={asking} onClose={() => setAsking(false)}>
        <p>
          “{book.title}”, its cast and its recordings go to Recitara’s trash folder. Files you saved
          elsewhere stay where they are.
        </p>
        <div className={styles.answers}>
          <Button look="quiet" onClick={() => setAsking(false)}>
            Keep it
          </Button>
          <Button look="solid" busy={remove.isPending} onClick={() => remove.mutate()}>
            Move to the trash
          </Button>
        </div>
      </Dialog>
    </>
  );
}
