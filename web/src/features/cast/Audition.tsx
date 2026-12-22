import { useState } from "react";

import type { AuditionRequest, Character, Delivery } from "@/api/types";
import { Select, TextArea } from "@/components/Fields";
import { PlayButton } from "@/components/PlayButton";
import { PLAIN } from "@/model/delivery";
import { typeset } from "@/model/typeset";

import { auditionTrack } from "./audition";
import styles from "./CharacterPanel.module.css";
import { useBook } from "@/shell/BookContext";

const MANNERS = {
  plain: ["Plainly", {}],
  whisper: ["Whispering", { loudness: "whisper" }],
  angry: ["Angrily", { emotion: "angry", loudness: "loud", intensity: 0.8 }],
  sad: ["Sadly", { emotion: "sad", intensity: 0.7 }],
  afraid: ["Afraid", { emotion: "afraid", intensity: 0.7 }],
  amused: ["Amused", { emotion: "amused" }],
  tender: ["Tenderly", { emotion: "tender", loudness: "soft" }],
  shout: ["Shouting", { loudness: "shout", intensity: 0.9 }],
} satisfies Record<string, [string, Partial<Delivery>]>;

type Manner = keyof typeof MANNERS;

/** The longest text the server speaks for an audition. */
const MAX_LENGTH = 600;

interface AuditionProps {
  character: Character;
  phase: number | null;
  /** What the voice is made of, e.g. "George 70 % + Lewis 30 %". */
  voiceLabel: string;
}

/** Hear the voice: one of the character's own lines, or any words you like. */
export function Audition({ character, phase, voiceLabel }: AuditionProps) {
  const { id } = useBook();
  const [text, setText] = useState("");
  const [manner, setManner] = useState<Manner>("plain");
  const [ownLine, setOwnLine] = useState("");
  const request: AuditionRequest = {
    ...(text.trim() ? { text: text.trim() } : {}),
    ...(phase === null ? {} : { phase }),
    ...(manner === "plain" ? {} : { delivery: { ...PLAIN, ...MANNERS[manner][1] } }),
  };
  return (
    <section className={styles.audition} aria-label="Audition">
      <PlayButton
        size="large"
        track={auditionTrack(id, character, request, (words) =>
          setOwnLine(text.trim() ? "" : words),
        )}
        what={`the voice of ${character.name}`}
      />
      <div>
        <TextArea
          label="Words to speak"
          rows={2}
          maxLength={MAX_LENGTH}
          placeholder={ownLine ? typeset(ownLine) : "A line of their own from the book"}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Select
          label="How"
          value={manner}
          options={(Object.keys(MANNERS) as Manner[]).map((key) => [key, MANNERS[key][0]] as const)}
          onChange={setManner}
        />
      </div>
      {voiceLabel && (
        <p className={styles.madeOf}>Voice made of {voiceLabel.replaceAll(" %", "\u00a0%")}</p>
      )}
    </section>
  );
}
