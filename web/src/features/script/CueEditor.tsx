import { Trash2 } from "lucide-react";
import { useState } from "react";

import type { Chapter, NewCue, SoundChange, SoundCue } from "@/api/types";
import { BasisLabel } from "@/components/Basis";
import { Button } from "@/components/Button";
import type { TextRange } from "@/model/prose";
import { wordsOf } from "@/model/sounds";
import { typeset } from "@/model/typeset";

import { LevelField } from "./LevelField";
import { NoteFrame } from "./NoteFrame";
import { SoundField } from "./SoundField";
import styles from "./SoundField.module.css";
import { SoundRules } from "./SoundRules";

interface CueEditorProps {
  chapter: Chapter;
  cue: SoundCue;
  onChange: (change: SoundChange) => void;
  onRemove: () => void;
  onClose: () => void;
}

/** A sound at certain words of the text. */
export function CueEditor({ chapter, cue, onChange, onRemove, onClose }: CueEditorProps) {
  return (
    <NoteFrame anchor={cue.id} label="Change this sound" onClose={onClose}>
      <p className={styles.quote}>“{typeset(chapter.text.slice(cue.at, cue.until))}”</p>
      {cue.reason && <p>{cue.reason}</p>}
      <BasisLabel basis={cue.basis} />
      <SoundField
        key={cue.sound}
        label="What can be heard"
        value={cue.sound}
        use="cue"
        action="Use this sound"
        onUse={(sound) => onChange({ sound })}
      />
      <LevelField use="cue" level={cue.level} onChange={(level) => onChange({ level })} />
      <div>
        <Button size="small" icon={<Trash2 aria-hidden />} onClick={onRemove}>
          Remove this sound
        </Button>
      </div>
      <SoundRules />
    </NoteFrame>
  );
}

interface NewCueEditorProps {
  chapter: Chapter;
  anchor: string;
  /** The line the sound belongs to; its words can be chosen. */
  line: TextRange;
  /** Words that were selected in the text, if any. */
  words: TextRange | null;
  busy: boolean;
  onAdd: (cue: NewCue) => void;
  onClose: () => void;
}

/** Puts a sound where there was none. */
export function NewCueEditor(props: NewCueEditorProps) {
  const { chapter, anchor, line, words, busy, onAdd, onClose } = props;
  const [range, setRange] = useState(words);
  return (
    <NoteFrame anchor={anchor} label="Add a sound here" onClose={onClose}>
      {words ? (
        <p className={styles.quote}>“{typeset(chapter.text.slice(words.start, words.end))}”</p>
      ) : (
        <WordPicker text={chapter.text} line={line} value={range} onChange={setRange} />
      )}
      <SoundField
        label="What can be heard"
        value=""
        use="cue"
        action="Add this sound"
        busy={busy}
        onUse={(sound) => {
          const at = range ?? wordsOf(chapter.text, line)[0] ?? line;
          onAdd({ at: at.start, until: at.end, sound });
        }}
      />
      <p className={styles.hint}>
        Say it in plain words, such as “owl at night” or “heavy door closing”. It is heard when the
        reader comes to the words above.
      </p>
    </NoteFrame>
  );
}

interface WordPickerProps {
  text: string;
  line: TextRange;
  value: TextRange | null;
  onChange: (range: TextRange) => void;
}

/** Choose words with one press each, for keyboards and fingers: the first, then the last. */
function WordPicker({ text, line, value, onChange }: WordPickerProps) {
  const words = wordsOf(text, line);
  const press = (word: TextRange) => {
    const single = value && words.some((w) => w.start === value.start && w.end === value.end);
    onChange(
      single
        ? { start: Math.min(value.start, word.start), end: Math.max(value.end, word.end) }
        : word,
    );
  };
  return (
    <fieldset>
      <legend className={styles.hint}>
        At which words? Press the first, then the last. Otherwise it starts with the line.
      </legend>
      <p className={styles.words}>
        {words.map((word) => (
          <span key={word.start}>
            <button
              type="button"
              aria-pressed={value !== null && word.start >= value.start && word.end <= value.end}
              onClick={() => press(word)}
            >
              {typeset(text.slice(word.start, word.end), "x")}
            </button>{" "}
          </span>
        ))}
      </p>
    </fieldset>
  );
}
