import { BookOpen } from "lucide-react";
import { type DragEvent, useRef, useState } from "react";

import { Button } from "@/components/Button";
import { notifyProblem } from "@/components/noticeStore";

import { ACCEPTED, fromDrop, fromInput, select, type Selection } from "./files";
import styles from "./NewBookPage.module.css";
import { ReadingOptions } from "./ReadingOptions";

export function FromFiles() {
  const [selection, setSelection] = useState<Selection | null>(null);
  const take = (chosen: Selection) =>
    chosen.files.length > 0
      ? setSelection(chosen)
      : notifyProblem(
          new Error(`There is no book in there. Recitara reads ${ACCEPTED.join(", ")}.`),
        );
  return (
    <section className={styles.way} aria-labelledby="from-files">
      <h2 id="from-files">From your computer</h2>
      {selection ? (
        <ReadingOptions
          key={selection.files.map((f) => f.path).join()}
          selection={selection}
          onBack={() => setSelection(null)}
        />
      ) : (
        <DropZone onFiles={take} />
      )}
    </section>
  );
}

function DropZone({ onFiles }: { onFiles: (selection: Selection) => void }) {
  const [over, setOver] = useState(false);
  const files = useRef<HTMLInputElement>(null);
  const folder = useRef<HTMLInputElement>(null);

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    fromDrop(event.dataTransfer.items)
      .then((found) => onFiles(select(found)))
      .catch(() => notifyProblem(new Error("These files could not be opened.")));
  };

  return (
    // Dropping is a shortcut; the two buttons do the same for keyboards and screen readers.
    // eslint-disable-next-line jsx-a11y/no-static-element-interactions
    <div
      className={styles.drop}
      data-over={over || undefined}
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
    >
      <BookOpen aria-hidden />
      <p className={styles.dropTitle}>Drop a book here</p>
      <p className={styles.soft}>
        EPUB, text, Word, PDF, web page or Markdown.
        <br />
        One file, or a folder with one file per chapter.
      </p>
      <div className={styles.buttons}>
        <Button look="solid" onClick={() => files.current?.click()}>
          Choose files
        </Button>
        <Button onClick={() => folder.current?.click()}>Choose a folder</Button>
      </div>
      <input
        ref={files}
        hidden
        type="file"
        multiple
        aria-label="Book files"
        accept={ACCEPTED.join()}
        onChange={(event) => onFiles(select(fromInput(event.target.files)))}
      />
      <input
        ref={folder}
        hidden
        type="file"
        aria-label="Folder of chapters"
        // React knows this attribute only in lower case, TypeScript not at all.
        {...{ webkitdirectory: "" }}
        onChange={(event) => onFiles(select(fromInput(event.target.files)))}
      />
    </div>
  );
}
