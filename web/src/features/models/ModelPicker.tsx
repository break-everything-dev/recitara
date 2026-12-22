import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";

import { queries } from "@/api/queries";
import type { ProviderEntry } from "@/api/types";
import { Choice, TextField } from "@/components/Fields";
import { Loaded } from "@/components/States";
import { ServerAddress } from "@/features/settings/ServerAddress";
import { WhereKeysAre } from "@/features/settings/WhereKeysAre";
import { list } from "@/model/format";
import { describeProvider, hasModels, hasOwnAddress, NO_MODEL } from "@/model/providers";

import styles from "./ModelPicker.module.css";

export interface ModelChoice {
  provider: string;
  /** Empty means the provider's usual model. */
  model: string;
}

interface ModelPickerProps {
  value: ModelChoice;
  onChange: (value: ModelChoice) => void;
}

/** Who reads the book first: a language model, or a set of rules. */
export function ModelPicker({ value, onChange }: ModelPickerProps) {
  const providers = useQuery(queries.providers());
  return (
    <Loaded query={providers} what="the language models">
      {(known) => <Picker providers={known} value={value} onChange={onChange} />}
    </Loaded>
  );
}

function Picker({ providers, value, onChange }: ModelPickerProps & { providers: ProviderEntry[] }) {
  const chosen = providers.find((provider) => provider.id === value.provider);
  const unready = providers.filter((provider) => !provider.configured);
  return (
    <div className={styles.picker}>
      <Choice
        legend="Who reads the book first?"
        layout="stack"
        value={value.provider}
        onChange={(provider) => onChange({ provider, model: "" })}
        options={[
          ...providers
            .filter((provider) => provider.configured || provider.id === value.provider)
            .map((provider) => ({ value: provider.id, ...describeProvider(provider) })),
          {
            value: NO_MODEL,
            label: "Without AI",
            hint: "Follows quotation marks and “said Alice”. Quick and private, but misses a lot.",
          },
        ]}
      />
      {chosen && hasOwnAddress(chosen) && (
        <ServerAddress
          key={`${chosen.id} ${chosen.base_url}`}
          label="Address of the server"
          placeholder="http://localhost:1234/v1"
          value={chosen.base_url}
          asSettings={(llm_base_url) => ({ llm_provider: chosen.id, llm_base_url })}
        />
      )}
      {chosen && hasModels(chosen) && (
        <ModelField
          key={chosen.id}
          provider={chosen}
          value={value.model}
          onChange={(model) => onChange({ ...value, model })}
        />
      )}
      {unready.length > 0 && (
        <p className={styles.note}>
          {list(unready.map((provider) => provider.name))} can be used after you add a key{" "}
          <WhereKeysAre />.
        </p>
      )}
    </div>
  );
}

interface ModelFieldProps {
  provider: ProviderEntry;
  value: string;
  onChange: (value: string) => void;
}

/**
 * Suggests what the provider offers right now, and accepts any other name. A name counts
 * once it is complete, that is when the field is left.
 */
function ModelField({ provider, value, onChange }: ModelFieldProps) {
  const [draft, setDraft] = useState(value);
  const listId = useId();
  const { data: offered = [] } = useQuery(queries.models(provider.id));
  return (
    <>
      <TextField
        label="Model"
        list={listId}
        spellCheck={false}
        value={draft}
        placeholder={provider.default_model}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => {
          if (draft.trim() !== value) onChange(draft.trim());
        }}
      />
      <datalist id={listId}>
        {[...new Set([...provider.models, ...offered])].map((model) => (
          <option key={model} value={model} />
        ))}
      </datalist>
    </>
  );
}
