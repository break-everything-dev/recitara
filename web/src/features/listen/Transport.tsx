import { RotateCcw, RotateCw } from "lucide-react";

import { playback, type Track, usePlayback } from "@/audio/playback";
import type { ChapterReport } from "@/api/types";
import { IconButton } from "@/components/Button";
import { PlayButton } from "@/components/PlayButton";
import { formatClock } from "@/model/format";
import { linesToHear } from "@/model/report";

import styles from "./Transport.module.css";

const RATES = [0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];
const BACK_S = 10;
const FORWARD_S = 30;

interface TransportProps {
  track: Track;
  duration: number;
  report: ChapterReport | undefined;
  onSeek: (time: number) => void;
}

/** The controls of the player, always at hand at the bottom of the page. */
export function Transport({ track, duration, report, onSeek }: TransportProps) {
  const state = usePlayback();
  const mine = state.id === track.id;
  const time = mine ? state.time : 0;
  const length = (mine && state.duration) || duration || 1;
  return (
    <section className={styles.transport} aria-label="Player" data-bottom-bar>
      <div className={styles.buttons}>
        <IconButton
          label={`Back ${BACK_S} seconds`}
          icon={<RotateCcw aria-hidden />}
          disabled={!mine}
          onClick={() => playback.seek(time - BACK_S)}
        />
        <PlayButton size="large" track={track} what={track.title ?? "this chapter"} />
        <IconButton
          label={`Forward ${FORWARD_S} seconds`}
          icon={<RotateCw aria-hidden />}
          disabled={!mine}
          onClick={() => playback.seek(time + FORWARD_S)}
        />
      </div>
      <div className={styles.position}>
        <p>
          <strong>{track.title}</strong>
          <span className="numbers">
            {formatClock(time)} of {formatClock(length)}
          </span>
        </p>
        <div className={styles.track}>
          <input
            type="range"
            aria-label="Position in the chapter"
            aria-valuetext={`${formatClock(time)} of ${formatClock(length)}`}
            min={0}
            max={length}
            step={1}
            value={Math.min(time, length)}
            style={{ "--share": `${(time / length) * 100}%` }}
            onChange={(event) => onSeek(Number(event.target.value))}
          />
          {report &&
            linesToHear(report).map((clip) => (
              <span
                key={clip.utterance_id}
                aria-hidden
                className={styles.mark}
                style={{ left: `${(clip.start_s / length) * 100}%` }}
              />
            ))}
        </div>
      </div>
      <label className={styles.rate}>
        <span>Speed</span>
        <select
          value={state.rate}
          onChange={(event) => playback.setRate(Number(event.target.value))}
        >
          {RATES.map((rate) => (
            <option key={rate} value={rate}>
              {rate} ×
            </option>
          ))}
        </select>
      </label>
    </section>
  );
}
