import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useLocation } from "wouter";

import { api, at } from "@/api/client";
import { queries } from "@/api/queries";
import type { Cast, Character } from "@/api/types";
import { Button } from "@/components/Button";
import { Select, Switch } from "@/components/Fields";
import { useBook } from "@/shell/BookContext";
import { notify, notifyProblem } from "@/components/noticeStore";

import styles from "./CharacterPanel.module.css";

interface CharacterOptionsProps {
  cast: Cast;
  character: Character;
  onChange: (character: Character) => void;
}

/** What should happen to this voice later, and who this really is. */
export function CharacterOptions({ cast, character, onChange }: CharacterOptionsProps) {
  return (
    <section className={styles.section}>
      <h3>Keeping this voice</h3>
      <Switch
        label="Lock this voice"
        hint="Nothing changes it but you, not even another reading."
        checked={character.voice_locked}
        onChange={(voice_locked) => onChange({ ...character, voice_locked })}
      />
      <Switch
        label="Use this voice in the next book of the series"
        hint="Switched off, the character comes along but gets a new voice."
        checked={character.reuse_voice}
        onChange={(reuse_voice) => onChange({ ...character, reuse_voice })}
      />
      {character.role !== "narrator" && <Merge cast={cast} character={character} />}
    </section>
  );
}

/** For "Mr. Otis" and "the Minister", when the reading took them for two people. */
function Merge({ cast, character }: { cast: Cast; character: Character }) {
  const { id } = useBook();
  const [keep, setKeep] = useState("");
  const [, navigate] = useLocation();
  const client = useQueryClient();
  const merge = useMutation({
    mutationFn: () =>
      api.post<Cast>(at`/projects/${id}/cast/merge`, { keep, absorb: character.id }),
    onSuccess: (merged) => {
      const kept = merged.characters.find((c) => c.id === keep);
      client.setQueryData(queries.cast(id).queryKey, merged);
      void client.invalidateQueries({ queryKey: ["project", id] });
      notify(`${character.name} and ${kept?.name ?? "the other"} are now one person.`);
      navigate(`/books/${id}/cast/${keep}`);
    },
    onError: notifyProblem,
  });
  const others = cast.characters
    .filter((c) => c.id !== character.id && c.role !== "narrator")
    .toSorted((a, b) => a.name.localeCompare(b.name));
  return (
    <div className={styles.merge}>
      <Select
        label="The same person as"
        value={keep}
        options={[["", "Nobody else"], ...others.map((c) => [c.id, c.name] as const)]}
        onChange={setKeep}
      />
      <Button disabled={!keep} busy={merge.isPending} onClick={() => merge.mutate()}>
        Merge
      </Button>
      {keep && (
        <p className={styles.soft}>
          All lines of {character.name} go to {others.find((c) => c.id === keep)?.name}, who keeps
          their voice.
        </p>
      )}
    </div>
  );
}
