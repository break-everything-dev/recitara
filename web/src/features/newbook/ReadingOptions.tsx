import { type SubmitEvent, useEffect, useState } from "react";

import { api } from "@/api/client";
import type { IngestOptions, ProjectDetail } from "@/api/types";
import { Button } from "@/components/Button";
import { Switch, TextField } from "@/components/Fields";
import { Problem } from "@/components/States";
import { count, formatSize, list } from "@/model/format";

import { plainText, type Selection } from "./files";
import styles from "./NewBookPage.module.css";
import { PatternField } from "./PatternField";
import { useOpenNewBook } from "./useOpenNewBook";

function uploadForm({ files }: Selection, options: IngestOptions): FormData {
  const form = new FormData();
  for (const { file, path } of files) {
    form.append("files", file, file.name);
    form.append("relative_paths", path);
  }
  form.append("options", JSON.stringify(options));
  return form;
}

interface ReadingOptionsProps {
  selection: Selection;
  onBack: () => void;
}

export function ReadingOptions({ selection, onBack }: ReadingOptionsProps) {
  const [options, setOptions] = useState<IngestOptions>({});
  const [text, setText] = useState("");
  const change = (changes: IngestOptions) => setOptions({ ...options, ...changes });
  const add = useOpenNewBook((chosen: IngestOptions) =>
    api.upload<ProjectDetail>("POST", "/projects", uploadForm(selection, chosen)),
  );

  useEffect(() => {
    let current = true;
    void plainText(selection).then((content) => {
      if (current) setText(content);
    });
    return () => {
      current = false;
    };
  }, [selection]);

  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    add.mutate(options);
  };

  const { files, ignored } = selection;
  return (
    <form onSubmit={submit} style={{ display: "contents" }}>
      <ul className={styles.files} aria-label="Chosen files">
        {files.map(({ file, path }) => (
          <li key={path}>
            <span>{path}</span>
            <span>{formatSize(file.size)}</span>
          </li>
        ))}
      </ul>
      {ignored.length > 0 && (
        <p className={styles.soft}>
          {count(ignored.length, "other file")} cannot be read as a book:{" "}
          {list(ignored.slice(0, 3))}
          {ignored.length > 3 && " and more"}.
        </p>
      )}
      <div className={styles.names}>
        <TextField
          label="Title"
          placeholder="Taken from the book"
          value={options.title ?? ""}
          onChange={(event) => change({ title: event.target.value })}
        />
        <TextField
          label="Author"
          placeholder="Taken from the book"
          value={options.author ?? ""}
          onChange={(event) => change({ author: event.target.value })}
        />
      </div>
      <details className={styles.advanced}>
        <summary>Chapters, footnotes and captions</summary>
        <div>
          <PatternField
            value={options.chapter_pattern ?? ""}
            onChange={(chapter_pattern) => change({ chapter_pattern })}
            text={text}
          />
          <Switch
            label="Read footnotes aloud"
            hint="They are read where the page has them."
            checked={options.read_footnotes ?? false}
            onChange={(read_footnotes) => change({ read_footnotes })}
          />
          <Switch
            label="Read captions of pictures aloud"
            checked={options.read_captions ?? false}
            onChange={(read_captions) => change({ read_captions })}
          />
        </div>
      </details>
      {add.error && <Problem title="This book could not be added">{add.error.message}</Problem>}
      <div className={styles.buttons}>
        <Button type="submit" look="solid" busy={add.isPending}>
          {add.isPending ? "Opening the book…" : "Add to the library"}
        </Button>
        <Button look="quiet" disabled={add.isPending} onClick={onBack}>
          Choose something else
        </Button>
      </div>
    </form>
  );
}
