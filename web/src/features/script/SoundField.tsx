import { type SubmitEvent, useState } from "react";

import { Button } from "@/components/Button";
import { TextField } from "@/components/Fields";
import { PlayButton } from "@/components/PlayButton";
import type { SoundUse } from "@/model/sounds";

import { soundTrack } from "./preview";
import styles from "./SoundField.module.css";

interface SoundFieldProps {
  label: string;
  /** The sound in plain words, or empty for a new one. */
  value: string;
  use: SoundUse;
  /** What the button does that takes the sound over. */
  action: string;
  busy?: boolean;
  onUse: (sound: string) => void;
}

/** A sound in plain words. You can hear what they lead to before you decide. */
export function SoundField({ label, value, use, action, busy = false, onUse }: SoundFieldProps) {
  const [draft, setDraft] = useState(value);
  const [found, setFound] = useState("");
  const words = draft.trim();
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    if (words && words !== value) onUse(words);
  };
  return (
    <form className={styles.field} onSubmit={submit}>
      <TextField
        label={label}
        placeholder={use === "bed" ? "rain on a window" : "door creaking"}
        maxLength={200}
        value={draft}
        onChange={(event) => {
          setDraft(event.target.value);
          setFound("");
        }}
      />
      <div className={styles.actions}>
        <PlayButton
          track={soundTrack(words, use === "bed", setFound)}
          what={words || "the sound"}
          disabled={words.length < 2}
        >
          Hear it
        </PlayButton>
        {words !== value && (
          <Button type="submit" look="solid" size="small" busy={busy} disabled={words.length < 2}>
            {action}
          </Button>
        )}
      </div>
      {found && (
        <p className={styles.found} role="status">
          {found}
        </p>
      )}
    </form>
  );
}
