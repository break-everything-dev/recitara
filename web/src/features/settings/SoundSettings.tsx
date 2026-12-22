import { type SubmitEvent, useState } from "react";

import type { ConfigView } from "@/api/types";
import { Button } from "@/components/Button";
import { Switch, TextField } from "@/components/Fields";

import styles from "./SettingsPage.module.css";

interface SoundSettingsProps {
  settings: ConfigView;
  onChange: (changes: Partial<ConfigView>) => void;
}

export function SoundSettings({ settings, onChange }: SoundSettingsProps) {
  const [folder, setFolder] = useState(settings.sound_folder);
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    onChange({ sound_folder: folder.trim() });
  };
  return (
    <section className={styles.section} aria-labelledby="sound-settings">
      <h2 id="sound-settings">Background sounds</h2>
      <form className={styles.inline} onSubmit={submit}>
        <TextField
          label="Folder with your own sounds"
          hint="Searched first. Name the files after what they are, such as “church bells.wav”."
          placeholder="/path/to/sounds"
          spellCheck={false}
          value={folder}
          onChange={(event) => setFolder(event.target.value)}
        />
        <Button type="submit" disabled={folder.trim() === settings.sound_folder}>
          Save folder
        </Button>
      </form>
      <Switch
        label="Fetch sounds from the internet"
        hint="Only recordings that are free of copyright. Switched off, Recitara makes its own."
        checked={settings.allow_sound_download}
        onChange={(allow_sound_download) => onChange({ allow_sound_download })}
      />
    </section>
  );
}
