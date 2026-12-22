import { useState } from "react";

import type { Delivery, Vocalisation } from "@/api/types";
import { Slider, TextField } from "@/components/Fields";

import styles from "./LineEditor.module.css";

interface LineNuancesProps {
  delivery: Delivery;
  states: [Vocalisation, string][];
  onChange: (changes: Partial<Delivery>) => void;
}

const paceWords = (pace: number) => (pace < 0.95 ? "slower" : pace > 1.05 ? "quicker" : "as usual");
const strengthWords = (intensity: number) =>
  intensity < 0.35 ? "a hint" : intensity > 0.7 ? "strong" : "clear";

/** What most lines do not need: strength, pace, breath and a note to the speaker. */
export function LineNuances({ delivery, states, onChange }: LineNuancesProps) {
  const [draft, setDraft] = useState(delivery);
  const settle = () => {
    const { pace, intensity } = draft;
    if (pace !== delivery.pace || intensity !== delivery.intensity) onChange({ pace, intensity });
  };
  const { vocalisations } = delivery;
  return (
    <details className={styles.nuances}>
      <summary>More ways to say it</summary>
      <Slider
        label="Strength of the mood"
        words={strengthWords(draft.intensity)}
        min={0}
        max={1}
        step={0.1}
        value={draft.intensity}
        onChange={(intensity) => setDraft({ ...draft, intensity })}
        onSettled={settle}
      />
      <Slider
        label="Pace"
        words={paceWords(draft.pace)}
        min={0.6}
        max={1.6}
        step={0.05}
        value={draft.pace}
        onChange={(pace) => setDraft({ ...draft, pace })}
        onSettled={settle}
      />
      <fieldset className={styles.states}>
        <legend>You can hear that they are</legend>
        {states.map(([state, word]) => (
          <label key={state}>
            <input
              type="checkbox"
              checked={vocalisations.includes(state)}
              onChange={(event) =>
                onChange({
                  vocalisations: event.target.checked
                    ? [...vocalisations, state]
                    : vocalisations.filter((v) => v !== state),
                })
              }
            />
            {word.toLowerCase()}
          </label>
        ))}
      </fieldset>
      <TextField
        label="Note to the speaker"
        hint="Some voices can follow it, others ignore it."
        defaultValue={delivery.note}
        onBlur={(event) => {
          if (event.target.value !== delivery.note) onChange({ note: event.target.value });
        }}
      />
    </details>
  );
}
