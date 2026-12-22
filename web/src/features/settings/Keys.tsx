import { useQuery } from "@tanstack/react-query";
import { type SubmitEvent, useState } from "react";

import { queries } from "@/api/queries";
import type { ConfigView } from "@/api/types";
import { Button } from "@/components/Button";
import { TextField } from "@/components/Fields";
import { capitalise } from "@/model/format";

import styles from "./SettingsPage.module.css";

type KeyValues = ConfigView["keys"];

interface KeysProps {
  /** "set" or "" for every key the app knows. The keys themselves never come back. */
  keys: KeyValues;
  onSave: (keys: KeyValues) => Promise<unknown>;
}

export function Keys({ keys, onSave }: KeysProps) {
  const engines = useQuery(queries.engines());
  const providers = useQuery(queries.providers());
  const names = new Map([
    ...(engines.data ?? []).map(({ info }) => [info.id, info.name] as const),
    ...(providers.data ?? []).map(({ id, name }) => [id, name] as const),
  ]);
  return (
    <section className={styles.section} aria-labelledby="keys">
      <h2 id="keys">Keys for online services</h2>
      <p className={styles.soft}>
        Keys stay on this computer and are only sent to the service they belong to. Once saved, a
        key is not shown again.
      </p>
      <ul className={styles.keys}>
        {Object.entries(keys).map(([id, value]) => (
          <KeyField
            key={id}
            name={keyName(id, names)}
            saved={value !== ""}
            onSave={(key) => onSave({ ...keys, [id]: key })}
          />
        ))}
      </ul>
    </section>
  );
}

/** "azure.region" becomes "Azure, region". */
function keyName(id: string, names: ReadonlyMap<string, string>): string {
  const [service = id, field] = id.split(".");
  const name = names.get(service) ?? capitalise(service);
  return field ? `${name}, ${field.replaceAll("_", " ")}` : name;
}

interface KeyFieldProps {
  name: string;
  saved: boolean;
  onSave: (key: string) => Promise<unknown>;
}

function KeyField({ name, saved, onSave }: KeyFieldProps) {
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const send = async (key: string) => {
    setBusy(true);
    // Failures are announced where the settings are saved; the text stays for another try.
    await onSave(key).then(
      () => setDraft(""),
      () => undefined,
    );
    setBusy(false);
  };
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    void send(draft.trim());
  };
  return (
    <li>
      <form onSubmit={submit}>
        <TextField
          label={name}
          type="password"
          autoComplete="off"
          spellCheck={false}
          placeholder={saved ? "Saved. Type to replace it" : "Not set"}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
        />
        <Button type="submit" busy={busy} disabled={!draft.trim()}>
          Save key
        </Button>
        {saved && (
          <Button look="quiet" disabled={busy} onClick={() => void send("")}>
            Forget
            <span className="visually-hidden"> the key for {name}</span>
          </Button>
        )}
      </form>
    </li>
  );
}
