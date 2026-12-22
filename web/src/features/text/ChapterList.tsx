import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Pencil } from "lucide-react";
import { type SubmitEvent, useState } from "react";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { ChapterInfo } from "@/api/types";
import { IconButton } from "@/components/Button";
import { formText } from "@/components/formText";
import { chapterName, count, estimateLength, formatLength } from "@/model/format";
import { useBook } from "@/shell/BookContext";
import { notifyProblem } from "@/shell/noticeStore";

import styles from "./TextPage.module.css";

type Change = Partial<Pick<ChapterInfo, "title" | "excluded">>;

/** Changes a chapter on the page at once, and takes it back if the server disagrees. */
function useChapterChange(id: string, index: number) {
  const client = useQueryClient();
  const { queryKey } = queries.chapters(id);
  return useMutation({
    mutationFn: (change: Change) => api.patch(at`/projects/${id}/chapters/${index}`, change),
    onMutate: async (change) => {
      await client.cancelQueries({ queryKey });
      const before = client.getQueryData<ChapterInfo[]>(queryKey);
      client.setQueryData<ChapterInfo[]>(queryKey, (chapters) =>
        chapters?.map((chapter) => (chapter.index === index ? { ...chapter, ...change } : chapter)),
      );
      return before;
    },
    onError: (error, _change, before) => {
      client.setQueryData(queryKey, before);
      notifyProblem(error);
    },
    onSettled: () => client.invalidateQueries({ queryKey: ["project", id] }),
  });
}

export function ChapterList() {
  const { chapters } = useBook();
  return (
    <section aria-labelledby="contents">
      <h2 id="contents">Contents</h2>
      <ol className={styles.contents}>
        {chapters.map((chapter) => (
          <ChapterRow key={chapter.index} chapter={chapter} />
        ))}
      </ol>
    </section>
  );
}

function ChapterRow({ chapter }: { chapter: ChapterInfo }) {
  const { id } = useBook();
  const [renaming, setRenaming] = useState(false);
  const change = useChapterChange(id, chapter.index);
  const name = chapterName(chapter.title, chapter.index);

  const rename = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const title = formText(event.currentTarget, "title");
    setRenaming(false);
    if (title && title !== chapter.title) change.mutate({ title });
  };

  return (
    <li data-excluded={chapter.excluded || undefined}>
      {renaming ? (
        <form onSubmit={rename} className={styles.rename}>
          <input
            name="title"
            aria-label={`New name for ${name}`}
            defaultValue={chapter.title}
            // The field was asked for a moment ago; the pointer or key is already here.
            // eslint-disable-next-line jsx-a11y/no-autofocus
            autoFocus
            onKeyDown={(event) => {
              if (event.key === "Escape") setRenaming(false);
            }}
          />
          <IconButton type="submit" label="Save the name" icon={<Check aria-hidden />} />
        </form>
      ) : (
        <>
          <span className={styles.chapterName}>{name}</span>
          <IconButton
            label={`Rename ${name}`}
            icon={<Pencil aria-hidden />}
            className={styles.pencil}
            onClick={() => setRenaming(true)}
          />
        </>
      )}
      <span className={styles.leader} aria-hidden />
      <span className={styles.length} title={count(chapter.words, "word")}>
        {chapter.excluded ? "left out" : formatLength(estimateLength(chapter.words))}
      </span>
      <label className={styles.include}>
        <input
          type="checkbox"
          checked={!chapter.excluded}
          onChange={(event) => change.mutate({ excluded: !event.target.checked })}
        />
        <span className="visually-hidden">Read {name} aloud</span>
      </label>
    </li>
  );
}
