import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { useSearchParams } from "wouter";

import { playback } from "@/audio/playback";
import type { Cast, Chapter, ChapterScript, Segment } from "@/api/types";
import { type LineAttributes, Prose } from "@/components/Prose";
import { useMargin } from "@/components/useMargin";
import { goesOn, needsCheck, neighbourToCheck } from "@/model/attribution";
import { describeDelivery } from "@/model/delivery";
import { changeLine } from "@/model/scriptChanges";
import type { VoiceColours } from "@/model/voiceColour";
import { useBook } from "@/shell/BookContext";

import { AddSoundHere } from "./AddSoundHere";
import { MarginEditor } from "./MarginEditor";
import { MarginNames } from "./MarginNames";
import { MarginNotes } from "./MarginNotes";
import { lineAt, type OpenNote } from "./openNote";
import { previewTrack } from "./preview";
import styles from "./ScriptPage.module.css";
import { ScriptToolbar } from "./ScriptToolbar";
import { useScriptChange } from "./useScriptChange";
import { useTextSelection } from "./useTextSelection";

interface ScriptEditorProps {
  chapter: Chapter;
  script: ChapterScript;
  cast: Cast;
  colours: VoiceColours;
}

const NAME_GAP = 2;
const NOTE_GAP = 12;

/** The prompt book: names on the left, the text, and on the right what is heard around it. */
export function ScriptEditor({ chapter, script, cast, colours }: ScriptEditorProps) {
  const { id } = useBook();
  const { segments } = script;
  const [params] = useSearchParams();
  const [selected, setSelected] = useState(() => askedFor(segments, params));
  const [note, setNote] = useState<OpenNote | null>(() =>
    selected ? { kind: "line", id: selected } : null,
  );
  const change = useScriptChange(id, script.chapter);

  const text = useRef<HTMLDivElement>(null);
  const names = useRef<HTMLDivElement>(null);
  const notes = useRef<HTMLDivElement>(null);
  const editor = useRef<HTMLDivElement>(null);
  useMargin(text, names, NAME_GAP);
  useMargin(text, notes, NOTE_GAP);
  useMargin(text, editor, 0);

  const selection = useTextSelection(text, chapter.text);

  const nameOf = (speaker: string) =>
    cast.characters.find((c) => c.id === speaker)?.name ?? "Nobody yet";

  const element = (segment: string) =>
    text.current?.querySelector<HTMLElement>(`[data-anchor="${CSS.escape(segment)}"]`);

  const visit = (segment: Segment | null | undefined, open = note !== null) => {
    if (!segment) return;
    setSelected(segment.id);
    setNote(open ? { kind: "line", id: segment.id } : null);
    const line = element(segment.id);
    line?.focus({ preventScroll: true });
    line?.scrollIntoView({ block: "center", behavior: "smooth" });
  };

  const close = () => {
    setNote(null);
    if (selected) element(selected)?.focus({ preventScroll: true });
  };

  // An address can point at a line, e.g. from a quotation on the cast page.
  const [arrival] = useState(selected);
  useEffect(() => {
    if (!arrival) return;
    text.current
      ?.querySelector(`[data-anchor="${CSS.escape(arrival)}"]`)
      ?.scrollIntoView({ block: "center" });
  }, [arrival]);

  const confirm = (segment: Segment) => {
    change.mutate(changeLine(segment, { speaker: segment.speaker }));
    visit(neighbourToCheck(segments, segment.id, 1));
  };

  const keys = (event: KeyboardEvent, segment: Segment) => {
    const position = segments.indexOf(segment);
    const act: Record<string, () => void> = {
      ArrowDown: () => visit(segments[position + 1]),
      ArrowUp: () => visit(segments[position - 1]),
      Enter: () => {
        visit(segment, true);
        requestAnimationFrame(() => editor.current?.querySelector("select")?.focus());
      },
      " ": () => playback.toggle(previewTrack(id, script.chapter, segment)),
      n: () => visit(neighbourToCheck(segments, segment.id, 1)),
      N: () => visit(neighbourToCheck(segments, segment.id, -1)),
      y: () => confirm(segment),
      s: () => setNote({ kind: "new", line: segment.id, words: null }),
    };
    const action = event.ctrlKey || event.metaKey || event.altKey ? undefined : act[event.key];
    if (!action) return;
    event.preventDefault();
    action();
  };

  const focusable = selected ?? segments[0]?.id;
  const lineProps = (segment: Segment): LineAttributes => {
    const how = describeDelivery(segment.delivery);
    const label = `${nameOf(segment.speaker)}${how && `, ${how}`}${needsCheck(segment) ? ", to check" : ""}`;
    return {
      role: "button",
      tabIndex: segment.id === focusable ? 0 : -1,
      "aria-pressed": segment.id === selected && note !== null,
      "aria-description": label,
      "data-selected": segment.id === selected || undefined,
      "data-check": needsCheck(segment) || undefined,
      onClick: () => {
        // The end of a selection is no click on the line where the button was let go.
        if (document.getSelection()?.isCollapsed === false) return;
        setSelected(segment.id);
        setNote({ kind: "line", id: segment.id });
      },
      onKeyDown: (event) => keys(event, segment),
    };
  };

  return (
    <div className={styles.page}>
      <ScriptToolbar
        chapter={chapter.index}
        script={script}
        selected={selected}
        onVisit={(segment) => visit(segment, true)}
      />
      <div className={styles.sheet}>
        <MarginNames ref={names} {...{ script, colours, nameOf }} />
        <div className={styles.text}>
          <Prose
            ref={text}
            {...{ chapter, script, colours, lineProps }}
            before={(segment, previous) =>
              colours.has(segment.speaker) &&
              !goesOn(segment, previous) && (
                <span className={styles.inlineName} aria-hidden>
                  {nameOf(segment.speaker)}
                </span>
              )
            }
          />
          {selection && (
            <AddSoundHere
              selection={selection}
              onAdd={({ start, end }) => {
                document.getSelection()?.removeAllRanges();
                const line = lineAt(script, start);
                if (line) setNote({ kind: "new", line, words: { start, end } });
              }}
            />
          )}
        </div>
        <div className={styles.notes}>
          <MarginNotes ref={notes} script={script} onOpen={setNote} />
          <MarginEditor
            ref={editor}
            {...{ chapter, cast, script, note }}
            busy={change.isPending}
            onChange={(wanted, done) =>
              change.mutate(wanted, done ? { onSuccess: done } : undefined)
            }
            onConfirm={confirm}
            onOpen={setNote}
            onClose={close}
          />
        </div>
      </div>
    </div>
  );
}

/** Finds the line named in the address, by id (`?line=`) or by position (`?at=`). */
function askedFor(segments: readonly Segment[], params: URLSearchParams): string | null {
  const line = params.get("line");
  if (line) return segments.find((s) => s.id === line)?.id ?? null;
  const offset = params.get("at");
  if (!offset) return null;
  return segments.findLast((s) => s.start <= Number(offset))?.id ?? null;
}
