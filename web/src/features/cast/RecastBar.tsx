import type { UseMutationResult } from "@tanstack/react-query";

import { playback } from "@/audio/playback";
import type { Character } from "@/api/types";
import { Button } from "@/components/Button";
import { useBook } from "@/shell/BookContext";

import { auditionTrack } from "./audition";
import styles from "./CharacterPanel.module.css";

interface RecastBarProps {
  character: Character;
  phase: number | null;
  /** The description changed since the voice was chosen. */
  outdated: boolean;
  recast: UseMutationResult<Character, Error, void>;
  onDone: () => void;
}

/** Finds a voice that fits the description, and plays it straight away. */
export function RecastBar({ character, phase, outdated, recast, onDone }: RecastBarProps) {
  const { id } = useBook();
  const start = () =>
    recast.mutate(undefined, {
      onSuccess: (fresh) => {
        onDone();
        void playback.play(auditionTrack(id, fresh, phase === null ? {} : { phase }));
      },
    });
  if (character.voice_locked) {
    return <p className={styles.soft}>This voice is locked. Unlock it below to find another.</p>;
  }
  return (
    <div className={styles.recast} data-outdated={outdated || undefined} role="status">
      <p>
        {outdated
          ? "The voice does not match this description yet."
          : "Not quite right? Change the description, or try another voice."}
      </p>
      <Button look={outdated ? "go" : "outline"} busy={recast.isPending} onClick={start}>
        {recast.isPending
          ? "Finding a voice…"
          : outdated
            ? "Find the voice and play it"
            : "Try another voice"}
      </Button>
    </div>
  );
}
