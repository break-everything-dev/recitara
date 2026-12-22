import { Lock } from "lucide-react";
import { Fragment } from "react";
import { Link } from "wouter";

import type { Character } from "@/api/types";
import { Marked } from "@/components/Basis";
import { PlayButton } from "@/components/PlayButton";
import { capitalise, count, list } from "@/model/format";
import { type VoiceColour, voiceStyle } from "@/model/voiceColour";
import { describeVoice } from "@/model/voiceWords";
import { useBook } from "@/shell/BookContext";

import { auditionTrack } from "./audition";
import styles from "./CastRow.module.css";

interface CastRowProps {
  character: Character;
  colour: VoiceColour | undefined;
  /** Number of lines compared with the largest part, 0 to 1. */
  share: number;
  current: boolean;
}

/** One entry of the cast list: name, part and the voice in a sentence. */
export function CastRow({ character, colour, share, current }: CastRowProps) {
  const { id } = useBook();
  const path = `/books/${id}/cast/${character.id}`;
  const narrator = character.role === "narrator";
  return (
    <li
      className={`${styles.row} ${colour ? "voice" : ""}`}
      style={voiceStyle(colour)}
      data-current={current || undefined}
      data-role={character.role}
    >
      <PlayButton track={auditionTrack(id, character)} what={`the voice of ${character.name}`} />
      <div className={styles.words}>
        <p className={styles.nameLine}>
          <Link href={path} className={styles.name} aria-current={current ? "true" : undefined}>
            {character.name}
          </Link>
          {character.voice_locked && (
            <Lock role="img" aria-label="Voice locked" className={styles.lock} />
          )}
        </p>
        {character.aliases.length > 0 && (
          <p className={styles.aliases}>also {list(character.aliases)}</p>
        )}
        <p className={styles.voice}>
          {describeVoice(character.design).map(({ attribute, text, basis }, index) => (
            <Fragment key={attribute}>
              {index > 0 && ", "}
              {/* A shortcut for the pointer; the panel lists the same with every key. */}
              <Link href={`${path}?why=${attribute}`} tabIndex={-1} className={styles.phrase}>
                <Marked basis={basis}>{index === 0 ? capitalise(text) : text}</Marked>
              </Link>
            </Fragment>
          ))}
          {character.phases.length > 1 && ". Changes in the course of the book"}.
        </p>
      </div>
      {!narrator && (
        <p className={styles.lines}>
          {count(character.line_count, "line")}
          <span className={styles.bar} style={{ "--share": share }} aria-hidden />
        </p>
      )}
    </li>
  );
}
