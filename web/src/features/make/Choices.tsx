import { useState } from "react";

import type { ProductionSettings } from "@/api/types";
import { Choice, Slider, Switch } from "@/components/Fields";
import { formatPercent } from "@/model/format";

import styles from "./MakePage.module.css";
import { SoundDiagram } from "./SoundDiagram";
import { useSettings } from "./useSettings";

export function Choices() {
  const { settings, change } = useSettings();
  return (
    <>
      <section className={styles.section}>
        <Choice<ProductionSettings["cast_mode"]>
          legend="Who reads"
          layout="stack"
          value={settings.cast_mode}
          onChange={(cast_mode) => change({ cast_mode })}
          options={[
            {
              value: "full_cast",
              label: "Full cast",
              hint: "Every character has a voice of their own, like a radio play.",
            },
            {
              value: "single_reader",
              label: "Single reader",
              hint: "The narrator reads everything, like a classic audiobook.",
            },
          ]}
        />
        <Choice<ProductionSettings["reading_style"]>
          legend="How they read"
          layout="stack"
          value={settings.reading_style}
          onChange={(reading_style) => change({ reading_style })}
          options={[
            {
              value: "dramatic",
              label: "Dramatic",
              hint: "They whisper, shout and tremble where the book says so.",
            },
            {
              value: "plain",
              label: "Plain",
              hint: "Calm and even throughout. Good for falling asleep.",
            },
          ]}
        />
      </section>
      <BackgroundSounds />
    </>
  );
}

function BackgroundSounds() {
  const { settings, change } = useSettings();
  const { soundscape } = settings;
  const [draft, setDraft] = useState(soundscape);
  const { bed_level, cue_level } = draft;
  const settle = () => {
    if (bed_level !== soundscape.bed_level || cue_level !== soundscape.cue_level) {
      change({ soundscape: { ...soundscape, bed_level, cue_level } });
    }
  };
  return (
    <section className={styles.section} aria-labelledby="sounds">
      <h2 id="sounds">Background sounds</h2>
      <Switch
        label="Let the scenes be heard"
        hint="Wind in the trees, a crackling fire, the clank of a chain. Always under the voices."
        checked={soundscape.enabled}
        onChange={(enabled) => change({ soundscape: { ...soundscape, enabled } })}
      />
      {soundscape.enabled && (
        <>
          <SoundDiagram bed={bed_level} cue={cue_level} />
          <div className={styles.pair}>
            <Slider
              label="During a scene"
              words={formatPercent(bed_level)}
              min={0}
              max={0.3}
              step={0.01}
              value={bed_level}
              onChange={(value) => setDraft({ ...draft, bed_level: value })}
              onSettled={settle}
            />
            <Slider
              label="When the text mentions it"
              words={formatPercent(cue_level)}
              min={0}
              max={1}
              step={0.05}
              value={cue_level}
              onChange={(value) => setDraft({ ...draft, cue_level: value })}
              onSettled={settle}
            />
          </div>
          <Switch
            label="Let rooms sound like rooms"
            hint="A church echoes, a bedroom does not."
            checked={soundscape.room_acoustics}
            onChange={(room_acoustics) => change({ soundscape: { ...soundscape, room_acoustics } })}
          />
        </>
      )}
    </section>
  );
}
