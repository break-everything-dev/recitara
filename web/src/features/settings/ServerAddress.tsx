import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/api/client";
import { queries } from "@/api/queries";
import type { ConfigUpdate, ConfigView } from "@/api/types";
import { Button } from "@/components/Button";
import { TextField } from "@/components/Fields";
import { notify, notifyProblem } from "@/components/noticeStore";

import styles from "./SettingsPage.module.css";

interface ServerAddressProps {
  label: string;
  value: string;
  placeholder: string;
  /** The settings that hold the address. */
  asSettings: (address: string) => ConfigUpdate;
}

/** The address of a server of your own. It can be set wherever it is needed. */
export function ServerAddress({ label, value, placeholder, asSettings }: ServerAddressProps) {
  const [draft, setDraft] = useState(value);
  const client = useQueryClient();
  const address = draft.trim();
  const save = useMutation({
    mutationFn: () => api.put<ConfigView>("/config", asSettings(address)),
    onSuccess: (saved) => {
      client.setQueryData(queries.config().queryKey, saved);
      void client.invalidateQueries({ queryKey: queries.engines().queryKey });
      void client.invalidateQueries({ queryKey: queries.providers().queryKey });
      void client.invalidateQueries({ queryKey: ["models"] });
      notify("Address saved.");
    },
    onError: notifyProblem,
  });
  // Not a form of its own, because it also appears inside of others.
  return (
    <div className={styles.inline}>
      <TextField
        label={label}
        type="url"
        inputMode="url"
        spellCheck={false}
        autoCapitalize="off"
        placeholder={placeholder}
        hint="With /v1 at the end, if the server uses it. Kept for all books."
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          if (address !== value) save.mutate();
        }}
      />
      <Button busy={save.isPending} disabled={address === value} onClick={() => save.mutate()}>
        Save address
      </Button>
    </div>
  );
}
