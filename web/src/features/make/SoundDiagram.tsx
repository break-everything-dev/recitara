import styles from "./SoundDiagram.module.css";

const WIDTH = 600;
const BASE = 92;
const VOICE_HEIGHT = 72;

/** Loudness as we hear it grows more slowly than the numbers do. */
const height = (level: number) => VOICE_HEIGHT * Math.sqrt(level);

interface SoundDiagramProps {
  /** Level during a scene, 0 to 1. */
  bed: number;
  /** Level when the text mentions the sound, 0 to 1. */
  cue: number;
}

/** Shows what the two sliders do: the sound swells at its word and settles again. */
export function SoundDiagram({ bed, cue }: SoundDiagramProps) {
  const low = BASE - height(bed);
  const high = BASE - height(cue);
  const area = [
    `M0 ${BASE}`,
    `V${low}`,
    `H215`,
    `C260 ${low} 255 ${high} 300 ${high}`,
    `H345`,
    `C405 ${high} 400 ${low} 470 ${low}`,
    `H${WIDTH}`,
    `V${BASE}`,
    `Z`,
  ].join(" ");
  return (
    <figure className={styles.diagram}>
      <p className={styles.line} aria-hidden>
        <span>It was a lovely evening, and</span> <strong>the leaves rustled</strong>{" "}
        <span>as they went by.</span>
      </p>
      <svg viewBox={`0 0 ${WIDTH} ${BASE}`} preserveAspectRatio="none" aria-hidden>
        <rect className={styles.voice} x="0" y={BASE - VOICE_HEIGHT} width={WIDTH} height="2" />
        <path className={styles.sound} d={area} />
      </svg>
      <figcaption>
        <span className={styles.voiceKey}>Voice</span>
        <span className={styles.soundKey}>Leaves, louder where the text names them</span>
      </figcaption>
    </figure>
  );
}
