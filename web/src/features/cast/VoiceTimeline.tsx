import { Plus } from "lucide-react";

import type { Character, VoicePhase } from "@/api/types";
import { Button } from "@/components/Button";
import { chapterStart, laterPhase, type VoiceStretch, withPhase } from "@/model/phases";
import { useBook } from "@/shell/BookContext";

import { PhaseEditor } from "./PhaseEditor";
import styles from "./VoiceTimeline.module.css";

interface VoiceTimelineProps {
  character: Character;
  stretches: VoiceStretch[];
  selected: VoiceStretch;
  onSelect: (stretch: VoiceStretch) => void;
  /** Reports the new phases and which stretch to open. */
  onChange: (phases: VoicePhase[], open: number) => void;
}

/** The book as a line, and on it the stretches in which this voice sounds different. */
export function VoiceTimeline({
  character,
  stretches,
  selected,
  onSelect,
  onChange,
}: VoiceTimelineProps) {
  const { chapters } = useBook();
  const changes = stretches.length > 1;
  const phase = selected.phase === null ? undefined : character.phases[selected.phase];

  const add = () => {
    const later = laterPhase(character, chapters);
    onChange(withPhase(character.phases, later), stretches.length);
  };

  if (!changes) {
    return (
      <div className={styles.single}>
        <p>One voice from beginning to end.</p>
        <Button size="small" icon={<Plus aria-hidden />} onClick={add}>
          Let it change during the book
        </Button>
      </div>
    );
  }
  return (
    <section className={styles.timeline} aria-label="How the voice changes during the book">
      <h3>During the book</h3>
      <div className={styles.track}>
        {stretches.map((stretch, index) => (
          <button
            key={stretch.phase ?? "opening"}
            type="button"
            aria-pressed={stretch === selected}
            className={styles.stretch}
            style={{
              "--from": stretch.from,
              "--width": stretch.to - stretch.from,
              "--depth": index / (stretches.length - 1),
              "--next": stretches[index + 1]?.glide
                ? (index + 1) / (stretches.length - 1)
                : undefined,
            }}
            data-drifts={stretches[index + 1]?.glide}
            onClick={() => onSelect(stretch)}
          >
            <span>{stretch.label}</span>
          </button>
        ))}
      </div>
      <div className={styles.ticks} aria-hidden>
        {chapters.map((chapter) => (
          <span key={chapter.index} style={{ "--from": chapterStart(chapters, chapter.index) }} />
        ))}
      </div>
      <p className={styles.ends} aria-hidden>
        <span>First page</span>
        <span>Last page</span>
      </p>
      {phase && selected.phase !== null && (
        <PhaseEditor
          key={selected.phase}
          phase={phase}
          onChange={(changed) => {
            const phases = withPhase(character.phases, changed, selected.phase ?? undefined);
            const offset = stretches.length - character.phases.length;
            onChange(phases, phases.indexOf(changed) + offset);
          }}
          onRemove={() =>
            onChange(
              character.phases.filter((_, index) => index !== selected.phase),
              0,
            )
          }
        />
      )}
      <Button size="small" look="quiet" icon={<Plus aria-hidden />} onClick={add}>
        Add another change
      </Button>
    </section>
  );
}
