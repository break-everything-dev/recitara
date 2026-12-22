import { ChevronLeft, ChevronRight, Keyboard } from "lucide-react";
import { useState } from "react";
import { useLocation } from "wouter";

import type { ChapterScript, Segment } from "@/api/types";
import { Button, IconButton } from "@/components/Button";
import { Dialog } from "@/components/Dialog";
import { Select } from "@/components/Fields";
import { linesToCheck, neighbourToCheck } from "@/model/attribution";
import { chapterName, count } from "@/model/format";
import { useBook } from "@/shell/BookContext";

import { Pronunciations } from "./Pronunciations";
import styles from "./ScriptToolbar.module.css";

interface ScriptToolbarProps {
  chapter: number;
  script: ChapterScript;
  selected: string | null;
  onVisit: (segment: Segment | null) => void;
}

export function ScriptToolbar({ chapter, script, selected, onVisit }: ScriptToolbarProps) {
  const { id, chapters } = useBook();
  const [, navigate] = useLocation();
  const readable = chapters.filter((c) => c.has_script && !c.excluded);
  const position = readable.findIndex((c) => c.index === chapter);
  const open = (index: number | undefined) =>
    index !== undefined && navigate(`/books/${id}/script/${index + 1}`);
  const optionName = (c: (typeof chapters)[number]) =>
    chapterName(c.title, c.index) + (c.lines_to_check ? `, ${c.lines_to_check} to check` : "");

  return (
    <div className={styles.toolbar}>
      <div className={styles.chapters}>
        <IconButton
          label="Previous chapter"
          icon={<ChevronLeft aria-hidden />}
          disabled={position <= 0}
          onClick={() => open(readable[position - 1]?.index)}
        />
        <Select
          label="Chapter"
          className={styles.chapter}
          value={String(chapter)}
          options={readable.map((c) => [String(c.index), optionName(c)])}
          onChange={(value) => open(Number(value))}
        />
        <IconButton
          label="Next chapter"
          icon={<ChevronRight aria-hidden />}
          disabled={position < 0 || position >= readable.length - 1}
          onClick={() => open(readable[position + 1]?.index)}
        />
      </div>
      <Checks
        script={script}
        selected={selected}
        onVisit={onVisit}
        elsewhere={readable.filter((c) => c.index !== chapter && c.lines_to_check)}
        onOpen={open}
      />
      <div className={styles.tools}>
        <Pronunciations />
        <KeyHelp />
      </div>
    </div>
  );
}

interface ChecksProps extends Pick<ScriptToolbarProps, "script" | "selected" | "onVisit"> {
  elsewhere: { index: number; title: string; lines_to_check?: number }[];
  onOpen: (chapter: number) => void;
}

/** Steps through the lines the reading was not sure about, and on to the next chapter. */
function Checks({ script, selected, onVisit, elsewhere, onOpen }: ChecksProps) {
  const lines = linesToCheck(script.segments);
  const next = elsewhere.find((c) => c.index > script.chapter) ?? elsewhere[0];
  if (lines.length === 0) {
    return (
      <div className={styles.checks} data-clear>
        <p role="status">Nothing to check in this chapter</p>
        {next && (
          <Button size="small" onClick={() => onOpen(next.index)}>
            {`Go to ${chapterName(next.title, next.index)}`}
          </Button>
        )}
      </div>
    );
  }
  return (
    <div className={styles.checks}>
      <p role="status">{count(lines.length, "line")} to check</p>
      <IconButton
        label="Previous line to check"
        icon={<ChevronLeft aria-hidden />}
        onClick={() => onVisit(neighbourToCheck(script.segments, selected, -1))}
      />
      <IconButton
        label="Next line to check"
        icon={<ChevronRight aria-hidden />}
        onClick={() => onVisit(neighbourToCheck(script.segments, selected, 1))}
      />
    </div>
  );
}

const KEYS: [string, string][] = [
  ["↑ ↓", "Move from line to line"],
  ["Enter", "Change the line"],
  ["Space", "Hear the line"],
  ["N", "Next line to check"],
  ["Shift N", "Previous line to check"],
  ["Y", "Yes, that is the right voice"],
  ["S", "Add a sound to the line"],
  ["Esc", "Close the note"],
];

function KeyHelp() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <IconButton
        label="Keys you can use here"
        icon={<Keyboard aria-hidden />}
        onClick={() => setOpen(true)}
      />
      <Dialog title="Keys for the script" open={open} onClose={() => setOpen(false)}>
        <p>
          Click a line first, or move to the text with Tab. To add a sound at certain words, select
          them.
        </p>
        <dl className={styles.keys}>
          {KEYS.map(([key, meaning]) => (
            <div key={key}>
              <dt>
                <kbd>{key}</kbd>
              </dt>
              <dd>{meaning}</dd>
            </div>
          ))}
        </dl>
      </Dialog>
    </>
  );
}
