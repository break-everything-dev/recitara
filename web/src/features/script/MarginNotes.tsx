import type { Ref } from "react";

import type { Ambience, ChapterScript, Room, Scene, SoundCue } from "@/api/types";
import { BasisLabel } from "@/components/Basis";
import { PlayButton } from "@/components/PlayButton";
import { capitalise } from "@/model/format";

import { soundTrack } from "./preview";
import styles from "./ScriptPage.module.css";

const ROOMS: Record<Room, string> = {
  none: "",
  small_room: "sounds like a small room",
  large_room: "sounds like a large room",
  hall: "echoes like a hall",
  church: "echoes like a church",
  cave: "echoes like a cave",
  outdoors: "sounds like open air",
};

interface MarginNotesProps {
  script: ChapterScript;
  ref: Ref<HTMLDivElement>;
}

/** Scenes and sounds, each with the reason why it is there. */
export function MarginNotes({ script, ref }: MarginNotesProps) {
  const firstLine = (scene: Scene) =>
    script.segments.find((s) => s.paragraph >= scene.first_paragraph)?.id ?? "";
  return (
    <div ref={ref}>
      {script.scenes.map((scene) => (
        <section
          key={scene.id}
          data-note={firstLine(scene)}
          className={`${styles.note} ${styles.scene}`}
        >
          <h3>{scene.setting || "New scene"}</h3>
          <p>
            {[scene.mood, ROOMS[scene.room]].filter(Boolean).map(capitalise).join(". ")}
            {(scene.mood || scene.room !== "none") && "."}
          </p>
          {scene.ambience.map((ambience) => (
            <Sound key={ambience.sound} sound={ambience} loop />
          ))}
        </section>
      ))}
      {script.cues.map((cue) => (
        <div key={cue.id} data-note={cue.id} className={styles.note}>
          <Sound sound={cue} loop={false} />
        </div>
      ))}
    </div>
  );
}

function Sound({ sound, loop }: { sound: Ambience | SoundCue; loop: boolean }) {
  return (
    <div className={styles.sound}>
      <PlayButton size="small" track={soundTrack(sound.sound, loop)} what={sound.sound} />
      <div>
        <p className={styles.soundName}>{capitalise(sound.sound)}</p>
        {sound.reason && <p>{sound.reason}</p>}
        <BasisLabel basis={sound.basis} />
      </div>
    </div>
  );
}
