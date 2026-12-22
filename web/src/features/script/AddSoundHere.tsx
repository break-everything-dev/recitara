import { Plus } from "lucide-react";

import { Button } from "@/components/Button";
import type { TextRange } from "@/model/prose";

import styles from "./ScriptPage.module.css";
import type { TextSelection } from "./useTextSelection";

interface AddSoundHereProps {
  selection: TextSelection;
  onAdd: (words: TextRange) => void;
}

/** Comes up below selected words. */
export function AddSoundHere({ selection: { words, top, left }, onAdd }: AddSoundHereProps) {
  return (
    <div className={styles.selection} style={{ top, left }}>
      <Button
        look="solid"
        size="small"
        icon={<Plus aria-hidden />}
        // Pressing a button would otherwise clear the selection it is about.
        onPointerDown={(event) => event.preventDefault()}
        onClick={() => onAdd(words)}
      >
        Add a sound here
      </Button>
    </div>
  );
}
