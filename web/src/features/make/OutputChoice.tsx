import type { AudioFormat, OutputSettings } from "@/api/types";
import { Select } from "@/components/Fields";

import styles from "./MakePage.module.css";
import { useSettings } from "./useSettings";

const FORMATS: { format: AudioFormat; label: string; about: string }[] = [
  { format: "mp3", label: "MP3", about: "Plays everywhere. One file per chapter." },
  { format: "m4b", label: "M4B audiobook", about: "One file with chapter marks." },
  { format: "opus", label: "Opus", about: "Smallest files, for newer players." },
  { format: "m4a", label: "M4A", about: "For Apple devices." },
  { format: "flac", label: "FLAC", about: "Lossless and compressed." },
  { format: "wav", label: "WAV", about: "Lossless and very large, for editing." },
];

const COMMON = new Set<AudioFormat>(["mp3", "m4b"]);
const LOSSLESS = new Set<AudioFormat>(["flac", "wav"]);

/** What kind of files come out. High resolution is one step further in. */
export function OutputChoice() {
  const { settings, change } = useSettings();
  const { output } = settings;
  const set = (changes: Partial<OutputSettings>) => change({ output: changes });

  const toggle = (format: AudioFormat, on: boolean) => {
    const formats = on ? [...output.formats, format] : output.formats.filter((f) => f !== format);
    // Without any format there would be nothing to take home.
    if (formats.length > 0) set({ formats });
  };
  const option = ({ format, label, about }: (typeof FORMATS)[number]) => {
    const chosen = output.formats.includes(format);
    return (
      <label key={format} className={styles.format}>
        <input
          type="checkbox"
          checked={chosen}
          disabled={chosen && output.formats.length === 1}
          onChange={(event) => toggle(format, event.target.checked)}
        />
        <span>
          <strong>{label}</strong> {about}
        </span>
      </label>
    );
  };
  const more = FORMATS.filter(({ format }) => !COMMON.has(format));

  return (
    <section className={styles.section} aria-labelledby="files">
      <h2 id="files">Files</h2>
      <div>{FORMATS.filter(({ format }) => COMMON.has(format)).map(option)}</div>
      <details className={styles.more} open={more.some((f) => output.formats.includes(f.format))}>
        <summary>More formats and high resolution</summary>
        <div>{more.map(option)}</div>
        <div className={styles.pair}>
          <Select
            label="Quality of MP3, M4B and the like"
            value={String(output.bitrate_kbps)}
            options={[
              ["64", "Small, 64 kbit/s"],
              ["128", "Good, 128 kbit/s"],
              ["192", "Very good, 192 kbit/s"],
              ["320", "Best, 320 kbit/s"],
            ]}
            onChange={(value) => set({ bitrate_kbps: Number(value) })}
          />
          <Select
            label="Resolution"
            hint={
              output.formats.some((f) => LOSSLESS.has(f))
                ? "24 bit applies to FLAC and WAV. Finished chapters are put together again, nothing is spoken anew."
                : "24 bit needs FLAC or WAV. Finished chapters are put together again, nothing is spoken anew."
            }
            value={`${output.sample_rate}/${output.bit_depth}`}
            options={[
              ["44100/16", "CD, 44.1 kHz and 16 bit"],
              ["48000/24", "Studio, 48 kHz and 24 bit"],
              ["96000/24", "High resolution, 96 kHz and 24 bit"],
              ["192000/24", "Highest resolution, 192 kHz and 24 bit"],
            ]}
            onChange={(value) => {
              const [sample_rate = 44100, bit_depth = 16] = value.split("/").map(Number);
              set({ sample_rate, bit_depth });
            }}
          />
        </div>
      </details>
    </section>
  );
}
