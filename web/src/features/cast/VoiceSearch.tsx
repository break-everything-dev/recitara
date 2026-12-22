import { playback } from "@/audio/playback";
import type { Character } from "@/api/types";
import { Button } from "@/components/Button";
import { PlayButton } from "@/components/PlayButton";
import { voiceLabel } from "@/model/phases";
import { useBook } from "@/shell/BookContext";

import { auditionTrack } from "./audition";
import styles from "./CharacterPanel.module.css";
import type { useCharacterActions } from "./useCharacter";

interface VoiceSearchProps extends ReturnType<typeof useCharacterActions> {
  character: Character;
  phase: number | null;
}

/**
 * A changed description finds its voice by itself; this says so and lets you hear it. If the
 * voice fits the words and still is not the one, another can be asked for.
 */
export function VoiceSearch({ character, phase, save, recast }: VoiceSearchProps) {
  const { id, project } = useBook();
  const request = phase === null ? {} : { phase };
  const another = () =>
    recast.mutate(undefined, {
      onSuccess: (fresh) => void playback.play(auditionTrack(id, fresh, request)),
    });

  if (character.voice_locked) {
    return (
      <p className={styles.soft}>
        This voice is locked, so it stays the same whatever the description says. Unlock it below to
        find another.
      </p>
    );
  }
  const searching = save.isPending || recast.isPending;
  const before = save.context?.before;
  const changed =
    save.isSuccess &&
    before !== undefined &&
    voiceLabel(before, phase, project.engine) !== voiceLabel(save.data, phase, project.engine);
  return (
    <div className={styles.search}>
      <p role="status">
        {searching
          ? "Finding a voice that fits…"
          : changed
            ? "A new voice was chosen to fit the description."
            : "Change the description, and the voice changes with it."}
      </p>
      <div>
        {changed && !searching && (
          <PlayButton track={auditionTrack(id, character, request)} what="the new voice">
            Hear it
          </PlayButton>
        )}
        <Button busy={recast.isPending} disabled={searching} onClick={another}>
          Find another voice
        </Button>
      </div>
    </div>
  );
}
