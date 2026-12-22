import { Link } from "wouter";

import type {
  Cast,
  Chapter,
  ChapterScript,
  Delivery,
  Emotion,
  Loudness,
  Segment,
  SegmentPatch,
  Vocalisation,
} from "@/api/types";
import { BasisLabel, EvidenceNote } from "@/components/Basis";
import { Button } from "@/components/Button";
import { Select } from "@/components/Fields";
import { PlayButton } from "@/components/PlayButton";
import { Place } from "@/features/cast/Place";
import { needsCheck } from "@/model/attribution";
import { EMOTIONS, LOUDNESS, VOCALISATIONS } from "@/model/delivery";
import { capitalise } from "@/model/format";
import { typeset } from "@/model/typeset";
import { useBook } from "@/shell/BookContext";

import styles from "./LineEditor.module.css";
import { LineNuances } from "./LineNuances";
import { LineSounds } from "./LineSounds";
import { NoteFrame } from "./NoteFrame";
import type { OpenNote } from "./openNote";
import { previewTrack } from "./preview";

interface LineEditorProps {
  chapter: Chapter;
  cast: Cast;
  script: ChapterScript;
  segment: Segment;
  onChange: (patch: SegmentPatch) => void;
  /** "Yes, it is them": settles an uncertain line and moves on. */
  onConfirm: () => void;
  onOpen: (note: OpenNote) => void;
  onClose: () => void;
}

const options = <T extends string>(words: Record<T, string>): [T, string][] =>
  (Object.entries(words) as [T, string][]).map(([key, word]) => [key, capitalise(word)]);

/** A note at one line: who says it, how, and why we think so. */
export function LineEditor(props: LineEditorProps) {
  const { chapter, cast, script, segment, onChange, onConfirm, onOpen, onClose } = props;
  const { id } = useBook();
  const { delivery } = segment;
  const speaker = cast.characters.find((c) => c.id === segment.speaker);
  const direct = (changes: Partial<Delivery>) =>
    onChange({ delivery: { ...delivery, ...changes } });

  return (
    <NoteFrame
      anchor={segment.id}
      label="Change this line"
      onClose={onClose}
      head={
        <PlayButton track={previewTrack(id, script.chapter, segment)} what="this line">
          Hear it
        </PlayButton>
      }
    >
      <p className={styles.words}>{typeset(chapter.text.slice(segment.start, segment.end))}</p>
      {needsCheck(segment) && (
        <div className={styles.unsure}>
          <p>The reading was not sure who says this.</p>
          <Button size="small" look="solid" onClick={onConfirm}>
            {`Yes, ${speaker?.name ?? "that is right"}`}
          </Button>
        </div>
      )}
      <Speaker {...{ cast, script, segment }} onChange={(id) => onChange({ speaker: id })} />
      {speaker && (
        <Link href={`/books/${id}/cast/${speaker.id}`} className={styles.toCast}>
          Open the voice of {speaker.name}
        </Link>
      )}
      <div className={styles.pair}>
        <Select<Emotion>
          label="Mood"
          value={delivery.emotion}
          options={options(EMOTIONS)}
          onChange={(emotion) => direct({ emotion })}
        />
        <Select<Loudness>
          label="Loudness"
          value={delivery.loudness}
          options={options(LOUDNESS)}
          onChange={(loudness) => direct({ loudness })}
        />
      </div>
      {delivery.basis !== "default" && (
        <div className={styles.why}>
          <BasisLabel basis={delivery.basis} />
          {delivery.evidence.length > 0 && (
            <EvidenceNote
              known={{ basis: delivery.basis, reason: "", evidence: delivery.evidence }}
              place={(evidence) => <Place evidence={evidence} />}
            />
          )}
        </div>
      )}
      <LineNuances
        delivery={delivery}
        states={options<Vocalisation>(VOCALISATIONS)}
        onChange={direct}
      />
      <LineSounds script={script} segment={segment} onOpen={onOpen} />
    </NoteFrame>
  );
}

interface SpeakerProps extends Pick<LineEditorProps, "cast" | "script" | "segment"> {
  onChange: (speaker: string) => void;
}

/** People who speak in this chapter come first; in a cast of fifty that saves a search. */
function Speaker({ cast, script, segment, onChange }: SpeakerProps) {
  const present = new Set(script.segments.map((s) => s.speaker));
  const known = cast.characters.some((c) => c.id === segment.speaker);
  const byName = cast.characters.toSorted(
    (a, b) => Number(present.has(b.id)) - Number(present.has(a.id)) || a.name.localeCompare(b.name),
  );
  return (
    <div>
      <Select
        label="Who speaks"
        value={segment.speaker}
        options={[
          ...(known ? [] : [[segment.speaker, "Nobody yet"] as const]),
          ...byName.map((c) => [c.id, c.name] as const),
        ]}
        onChange={onChange}
      />
      <p className={styles.basis}>
        <BasisLabel basis={segment.speaker_basis} />
      </p>
    </div>
  );
}
