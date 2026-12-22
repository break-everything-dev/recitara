import { ArrowLeft } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "wouter";

import type { Cast, Character, VoiceDesign } from "@/api/types";
import { EvidenceNote } from "@/components/Basis";
import { capitalise, count, list } from "@/model/format";
import { voiceStretches } from "@/model/phases";
import { type VoiceColour, voiceStyle } from "@/model/voiceColour";
import { useBook } from "@/shell/BookContext";

import { Audition } from "./Audition";
import styles from "./CharacterPanel.module.css";
import { CharacterOptions } from "./CharacterOptions";
import { EditNames } from "./EditNames";
import { Place } from "./Place";
import { RecastBar } from "./RecastBar";
import { useCharacterActions } from "./useCharacter";
import { VoiceAttributes } from "./VoiceAttributes";
import { VoiceTimeline } from "./VoiceTimeline";

const PART = {
  narrator: "tells the story",
  main: "leading part",
  supporting: "supporting part",
  minor: "small part",
  group: "several voices together",
};

interface CharacterPanelProps {
  cast: Cast;
  character: Character;
  colour: VoiceColour | undefined;
}

/** Everything about one voice: hear it, see why it is so, change it. */
export function CharacterPanel({ cast, character, colour }: CharacterPanelProps) {
  const { id, project, chapters } = useBook();
  const { save, recast } = useCharacterActions(id, character.id);
  const stretches = voiceStretches(character, chapters);
  const [position, setPosition] = useState(0);
  const [outdated, setOutdated] = useState(false);
  const panel = useRef<HTMLElement>(null);
  const stretch = stretches[Math.min(position, stretches.length - 1)];

  // The bar with the button comes up over the lower edge of the panel, where the control
  // that was just used may be.
  useEffect(() => {
    if (outdated) panel.current?.querySelector("[data-open]")?.scrollIntoView({ block: "nearest" });
  }, [outdated]);

  if (!stretch) return null;

  const change = (design: VoiceDesign) => {
    const phases = character.phases.map((phase, index) =>
      index === stretch.phase ? { ...phase, design } : phase,
    );
    save.mutate(stretch.phase === null ? { ...character, design } : { ...character, phases }, {
      onSuccess: () => setOutdated(true),
    });
  };

  return (
    <aside
      ref={panel}
      className={`${styles.panel} ${colour ? "voice" : ""}`}
      style={voiceStyle(colour)}
      aria-label={character.name}
    >
      <Link href={`/books/${id}/cast`} className={styles.back}>
        <ArrowLeft aria-hidden /> The whole cast
      </Link>
      <header className={styles.head}>
        <h2>{character.name}</h2>
        <p className={styles.soft}>
          {capitalise(PART[character.role])}
          {character.role !== "narrator" && `, ${count(character.line_count, "line")}`}
          {character.aliases.length > 0 && `. Also ${list(character.aliases)}`}
        </p>
        {character.summary && <p>{character.summary}</p>}
        <EditNames character={character} onSave={(changed) => save.mutate(changed)} />
      </header>

      <Audition
        character={character}
        phase={stretch.phase}
        voiceLabel={character.voices[project.engine]?.label ?? ""}
      />

      <VoiceTimeline
        character={character}
        stretches={stretches}
        selected={stretch}
        onSelect={(next) => setPosition(stretches.indexOf(next))}
        onChange={(phases, open) => {
          save.mutate({ ...character, phases }, { onSuccess: () => setOutdated(true) });
          setPosition(open);
        }}
      />

      <VoiceAttributes design={stretch.design} onChange={change} />

      <RecastBar
        character={character}
        phase={stretch.phase}
        outdated={outdated}
        recast={recast}
        onDone={() => setOutdated(false)}
      />

      {character.traits.length > 0 && (
        <section className={styles.section}>
          <h3>What else the reading found</h3>
          <dl className={styles.traits}>
            {character.traits.map(({ attribute, detail }) => (
              <div key={`${attribute} ${detail.value}`}>
                <dt>{capitalise(attribute)}</dt>
                <dd>
                  <p>{capitalise(detail.value)}</p>
                  <EvidenceNote
                    known={detail}
                    place={(evidence) => <Place evidence={evidence} />}
                  />
                </dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <CharacterOptions
        cast={cast}
        character={character}
        onChange={(changed) => save.mutate(changed)}
      />
    </aside>
  );
}
