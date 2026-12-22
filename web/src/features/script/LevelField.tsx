import { useState } from "react";

import { Button } from "@/components/Button";
import { Slider } from "@/components/Fields";
import { describeLevel, levelRange, type SoundUse, usualLevel } from "@/model/sounds";
import { useBook } from "@/shell/BookContext";

import styles from "./SoundField.module.css";

interface LevelFieldProps {
  use: SoundUse;
  /** `null` means: as loud as sounds of this kind are in the whole book. */
  level: number | null;
  onChange: (level: number | null) => void;
}

/** How loud a sound is under the voices, here or as everywhere. */
export function LevelField({ use, level, onChange }: LevelFieldProps) {
  const { project } = useBook();
  const usual = usualLevel(project.settings, use);
  const [draft, setDraft] = useState<number | null>(null);
  const shown = draft ?? level ?? usual;
  const own = draft !== null || level !== null;
  return (
    <div className={styles.level}>
      <Slider
        label="How loud"
        words={own ? describeLevel(shown) : `${describeLevel(usual)}, as in the whole book`}
        min={0}
        {...levelRange(use, shown)}
        value={shown}
        onChange={setDraft}
        onSettled={() => {
          if (draft !== null && draft !== level) onChange(draft);
          setDraft(null);
        }}
      />
      <div className={styles.actions}>
        {level !== 0 && (
          <Button size="small" look="quiet" onClick={() => onChange(0)}>
            Silence it
          </Button>
        )}
        {level !== null && (
          <Button size="small" look="quiet" onClick={() => onChange(null)}>
            As loud as in the whole book
          </Button>
        )}
      </div>
    </div>
  );
}
