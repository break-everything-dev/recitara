import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import type { Room, Scene, SceneChange } from "@/api/types";
import { Button } from "@/components/Button";
import { Select, TextField } from "@/components/Fields";
import { ROOMS } from "@/model/sounds";

import { LevelField } from "./LevelField";
import { NoteFrame } from "./NoteFrame";
import { SoundField } from "./SoundField";
import styles from "./SoundField.module.css";
import { SoundRules } from "./SoundRules";

interface SceneEditorProps {
  scene: Scene;
  anchor: string;
  onChange: (change: SceneChange) => void;
  onClose: () => void;
}

const roomOptions = Object.entries(ROOMS).map(
  ([room, { choice }]) => [room as Room, choice] as const,
);

/** Where a scene takes place, and what can be heard behind the voices all the while. */
export function SceneEditor({ scene, anchor, onChange, onClose }: SceneEditorProps) {
  const [setting, setSetting] = useState(scene.setting);
  const [adding, setAdding] = useState(false);
  const beds = scene.ambience.map(({ sound, level }) => ({ sound, level }));
  const replace = (index: number, change: Partial<(typeof beds)[number]>) =>
    onChange({ ambience: beds.map((bed, i) => (i === index ? { ...bed, ...change } : bed)) });

  return (
    <NoteFrame anchor={anchor} label="Change this scene" onClose={onClose}>
      <TextField
        label="Where it takes place"
        value={setting}
        onChange={(event) => setSetting(event.target.value)}
        onBlur={() => {
          if (setting.trim() !== scene.setting) onChange({ setting: setting.trim() });
        }}
      />
      <Select
        label="The voices sound as if in"
        value={scene.room}
        options={roomOptions}
        onChange={(room) => onChange({ room })}
      />
      {beds.map(({ sound, level }, index) => (
        <div key={`${index} ${sound}`} className={styles.bed}>
          <SoundField
            label={beds.length > 1 ? `Background sound ${index + 1}` : "Background sound"}
            value={sound}
            use="bed"
            action="Use this sound"
            onUse={(words) => replace(index, { sound: words })}
          />
          <LevelField
            use="bed"
            level={level}
            onChange={(next) => replace(index, { level: next })}
          />
          <Button
            size="small"
            look="quiet"
            icon={<Trash2 aria-hidden />}
            onClick={() => onChange({ ambience: beds.filter((_, i) => i !== index) })}
          >
            Remove this sound
          </Button>
        </div>
      ))}
      {adding || beds.length === 0 ? (
        <SoundField
          // A new field for the next sound, once this one is in the list.
          key={beds.length}
          label={beds.length === 0 ? "Background sound, none so far" : "Another background sound"}
          value=""
          use="bed"
          action="Add this sound"
          onUse={(sound) => {
            onChange({ ambience: [...beds, { sound, level: null }] });
            setAdding(false);
          }}
        />
      ) : (
        <div>
          <Button size="small" icon={<Plus aria-hidden />} onClick={() => setAdding(true)}>
            Add a background sound
          </Button>
        </div>
      )}
      <SoundRules />
    </NoteFrame>
  );
}
