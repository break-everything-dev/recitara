import { AudioWaveform, Plus, Trees } from "lucide-react";

import type { ChapterScript, Segment } from "@/api/types";
import { Button } from "@/components/Button";
import { capitalise } from "@/model/format";

import styles from "./LineEditor.module.css";
import type { OpenNote } from "./openNote";

interface LineSoundsProps {
  script: ChapterScript;
  segment: Segment;
  onOpen: (note: OpenNote) => void;
}

/** What is heard around a line: the scene it belongs to and the sounds it mentions. */
export function LineSounds({ script, segment, onOpen }: LineSoundsProps) {
  const scene = script.scenes.find(
    (s) => s.first_paragraph <= segment.paragraph && segment.paragraph <= s.last_paragraph,
  );
  const cues = script.cues.filter((cue) => cue.at < segment.end && cue.until > segment.start);
  return (
    <div className={styles.sounds}>
      <h3>Heard around it</h3>
      <ul>
        {scene && (
          <li>
            <button type="button" onClick={() => onOpen({ kind: "scene", id: scene.id })}>
              <Trees aria-hidden />
              {scene.ambience.map((bed) => capitalise(bed.sound)).join("; ") ||
                "No background sound"}
            </button>
          </li>
        )}
        {cues.map((cue) => (
          <li key={cue.id}>
            <button type="button" onClick={() => onOpen({ kind: "cue", id: cue.id })}>
              <AudioWaveform aria-hidden />
              {capitalise(cue.sound)}
            </button>
          </li>
        ))}
      </ul>
      <Button
        size="small"
        icon={<Plus aria-hidden />}
        onClick={() => onOpen({ kind: "new", line: segment.id, words: null })}
      >
        Add a sound here
      </Button>
    </div>
  );
}
