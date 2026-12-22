import { Pencil } from "lucide-react";
import { type SubmitEvent, useState } from "react";

import type { Character } from "@/api/types";
import { Button } from "@/components/Button";
import { Dialog } from "@/components/Dialog";
import { Select, TextArea, TextField } from "@/components/Fields";

import styles from "./CharacterPanel.module.css";

const ROLES: [Character["role"], string][] = [
  ["main", "Leading part"],
  ["supporting", "Supporting part"],
  ["minor", "Small part"],
  ["group", "Several voices together"],
];

interface EditNamesProps {
  character: Character;
  onSave: (character: Character) => void;
}

export function EditNames({ character, onSave }: EditNamesProps) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(character.name);
  const [aliases, setAliases] = useState(character.aliases.join("\n"));
  const [role, setRole] = useState(character.role);

  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    const others = aliases.split("\n").map((alias) => alias.trim());
    onSave({ ...character, name: name.trim(), aliases: others.filter(Boolean), role });
    setOpen(false);
  };

  return (
    <>
      <Button
        size="small"
        look="quiet"
        icon={<Pencil aria-hidden />}
        className={styles.editNames}
        onClick={() => setOpen(true)}
      >
        Edit names and part
      </Button>
      <Dialog title={character.name} open={open} onClose={() => setOpen(false)}>
        <form className={styles.form} onSubmit={submit}>
          <TextField
            label="Name"
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <TextArea
            label="Other names"
            hint="One on each line: nicknames, titles, maiden names."
            value={aliases}
            onChange={(event) => setAliases(event.target.value)}
          />
          {character.role !== "narrator" && (
            <Select label="Part" value={role} options={ROLES} onChange={setRole} />
          )}
          <Button type="submit" look="solid">
            Save names
          </Button>
        </form>
      </Dialog>
    </>
  );
}
