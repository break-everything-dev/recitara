import { LoaderCircle, Pause, Play } from "lucide-react";

import { playback, type Track, usePlayback } from "@/audio/playback";

import styles from "./PlayButton.module.css";

interface PlayButtonProps {
  track: Track;
  /** What will be heard, e.g. "Mrs. Umney". Completes "Play …" and "Pause …". */
  what: string;
  size?: "small" | "medium" | "large";
  /** Words next to the symbol. */
  children?: string;
  disabled?: boolean;
}

export function PlayButton({ track, what, size = "medium", children, disabled }: PlayButtonProps) {
  const { id, status, error } = usePlayback();
  const mine = id === track.id;
  const playing = mine && status === "playing";
  const loading = mine && status === "loading";
  const Symbol = loading ? LoaderCircle : playing ? Pause : Play;
  return (
    <span className={styles.wrapper}>
      <button
        type="button"
        className={`${styles.play} ${styles[size]} ${children ? styles.worded : ""}`}
        data-playing={playing || undefined}
        // The name has to contain the words that can be seen, for people who speak to buttons.
        aria-label={
          children && !playing ? `${children}: ${what}` : `${playing ? "Pause" : "Play"} ${what}`
        }
        aria-busy={loading || undefined}
        disabled={disabled}
        onClick={() => playback.toggle(track)}
      >
        <Symbol aria-hidden className={loading ? styles.turning : undefined} />
        {children && <span aria-hidden>{playing ? "Pause" : children}</span>}
      </button>
      {error?.id === track.id && (
        <span role="alert" className={styles.error}>
          {error.message}
        </span>
      )}
    </span>
  );
}
