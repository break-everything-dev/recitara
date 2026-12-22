import { Pencil } from "lucide-react";
import type { Ref } from "react";

import type { Ambience, ChapterScript, SoundCue } from "@/api/types";
import { BasisLabel } from "@/components/Basis";
import { PlayButton } from "@/components/PlayButton";
import { capitalise } from "@/model/format";
import { describeAtmosphere, levelNote } from "@/model/sounds";

import type { OpenNote } from "./openNote";
import { sceneAnchor } from "./openNote";
import { soundTrack } from "./preview";
import styles from "./ScriptPage.module.css";

interface MarginNotesProps {
  script: ChapterScript;
  onOpen: (note: OpenNote) => void;
  ref: Ref<HTMLDivElement>;
}

/** Scenes and sounds, each with the reason why it is there. A press on one changes it. */
export function MarginNotes({ script, onOpen, ref }: MarginNotesProps) {
  return (
    <div ref={ref}>
      {script.scenes.map((scene) => (
        <section
          key={scene.id}
          data-note={sceneAnchor(script, scene)}
          className={`${styles.note} ${styles.scene}`}
        >
          <h2>
            <Change
              label={`Change the scene: ${scene.setting || "no place given"}`}
              onClick={() => onOpen({ kind: "scene", id: scene.id })}
            >
              {scene.setting || "A new scene"}
            </Change>
          </h2>
          <p>{describeAtmosphere(scene)}</p>
          {scene.ambience.map((bed) => (
            <Sound key={bed.sound} sound={bed} loop />
          ))}
          {scene.ambience.length === 0 && <p>No background sound.</p>}
        </section>
      ))}
      {script.cues.map((cue) => (
        <div key={cue.id} data-note={cue.id} className={styles.note}>
          <Sound sound={cue} loop={false} onChange={() => onOpen({ kind: "cue", id: cue.id })} />
        </div>
      ))}
    </div>
  );
}

interface ChangeProps {
  label: string;
  onClick: () => void;
  children: string;
}

/** The first words of a note. The whole note reacts to the pointer as if it were them. */
function Change({ label, onClick, children }: ChangeProps) {
  return (
    <button type="button" className={styles.change} aria-label={label} onClick={onClick}>
      {children}
      <Pencil aria-hidden />
    </button>
  );
}

interface SoundProps {
  sound: Ambience | SoundCue;
  loop: boolean;
  onChange?: () => void;
}

function Sound({ sound, loop, onChange }: SoundProps) {
  const name = capitalise(sound.sound);
  const level = levelNote(sound.level);
  return (
    <div className={styles.sound}>
      <PlayButton size="small" track={soundTrack(sound.sound, loop)} what={sound.sound} />
      <div>
        <p className={styles.soundName}>
          {onChange ? (
            <Change label={`Change the sound: ${sound.sound}`} onClick={onChange}>
              {name}
            </Change>
          ) : (
            name
          )}
        </p>
        {level && <p>{level}</p>}
        {sound.reason && <p>{sound.reason}</p>}
        <BasisLabel basis={sound.basis} />
      </div>
    </div>
  );
}
