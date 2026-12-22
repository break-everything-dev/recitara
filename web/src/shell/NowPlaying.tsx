import { Pause, Play } from "lucide-react";
import { Link } from "wouter";

import { playback, usePlayback } from "@/audio/playback";
import { IconButton } from "@/components/Button";

import styles from "./Spine.module.css";

/** Keeps a chapter within reach when it plays on while you look at something else. */
export function NowPlaying({ listenPath }: { listenPath: string }) {
  const { id, title, status } = usePlayback();
  if (!id || !title) return null;
  const playing = status === "playing";
  return (
    <div className={styles.playing}>
      <IconButton
        label={playing ? "Pause" : "Play on"}
        icon={playing ? <Pause aria-hidden /> : <Play aria-hidden />}
        // The same track again: that is what tells the player to pause or go on.
        onClick={() => playback.toggle({ id, source: "" })}
      />
      <Link href={listenPath}>{title}</Link>
    </div>
  );
}
