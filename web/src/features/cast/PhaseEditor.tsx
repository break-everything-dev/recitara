import { useQuery } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useState } from "react";

import { queries } from "@/api/queries";
import type { VoicePhase } from "@/api/types";
import { Button } from "@/components/Button";
import { Choice, Select, TextField } from "@/components/Fields";
import { automaticEngine } from "@/model/engines";
import { chapterName } from "@/model/format";
import { typeset } from "@/model/typeset";
import { useBook } from "@/shell/BookContext";

import styles from "./VoiceTimeline.module.css";

interface PhaseEditorProps {
  phase: VoicePhase;
  onChange: (phase: VoicePhase) => void;
  onRemove: () => void;
}

/** One stretch of the book: its name, where it begins, and how the voice gets there. */
export function PhaseEditor({ phase, onChange, onRemove }: PhaseEditorProps) {
  const { id, chapters, project } = useBook();
  const [label, setLabel] = useState(phase.label);
  const { data: chapter } = useQuery(queries.chapter(id, phase.chapter));
  const paragraphs = (chapter?.paragraphs ?? [])
    .filter((paragraph) => paragraph.kind !== "break")
    .map(({ index, start, end }): [string, string] => [
      String(index),
      typeset(chapter?.text.slice(start, Math.min(end, start + 60)) ?? ""),
    ]);
  const { data: engines = [] } = useQuery(queries.engines());
  const engine = engines.find((e) => e.info.id === project.engine) ?? automaticEngine(engines);
  const canBlend = engine?.info.capabilities.voice_blending ?? true;
  const opening = phase.chapter === 0 && phase.paragraph === 0;
  return (
    <details className={styles.editor}>
      <summary>Name, place and manner of this change</summary>
      <TextField
        label="Name of this stretch"
        placeholder="50 years old"
        value={label}
        onChange={(event) => setLabel(event.target.value)}
        onBlur={() => {
          if (label.trim() && label !== phase.label) onChange({ ...phase, label: label.trim() });
        }}
      />
      {!opening && (
        <>
          <Select
            label="Begins in"
            value={String(phase.chapter)}
            options={chapters.map(({ index, title }) => [String(index), chapterName(title, index)])}
            onChange={(value) => onChange({ ...phase, chapter: Number(value), paragraph: 0 })}
          />
          <Select
            label="At the paragraph"
            value={String(phase.paragraph)}
            options={paragraphs.length > 0 ? paragraphs : [[String(phase.paragraph), "…"]]}
            onChange={(value) => onChange({ ...phase, paragraph: Number(value) })}
          />
          <Choice
            legend="The voice changes"
            value={phase.glide ? "gradual" : "sudden"}
            options={[
              { value: "sudden", label: "Suddenly, here" },
              { value: "gradual", label: "Gradually, until here", disabled: !canBlend },
            ]}
            onChange={(value) => onChange({ ...phase, glide: value === "gradual" })}
          />
          {!canBlend && engine && (
            <p className={styles.note}>
              {engine.info.name} cannot mix its voices, so there is no gradual way from one to the
              other.{" "}
              {phase.glide
                ? "The voice will switch in one step, about half way."
                : "The voice switches in one step."}
            </p>
          )}
        </>
      )}
      <Button size="small" look="quiet" icon={<Trash2 aria-hidden />} onClick={onRemove}>
        Remove this change
      </Button>
    </details>
  );
}
