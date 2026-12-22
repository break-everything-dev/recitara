import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/api/client";
import { queries } from "@/api/queries";
import type { ConfigUpdate, ConfigView } from "@/api/types";
import { Choice } from "@/components/Fields";
import { Loaded } from "@/components/States";
import { EnginePicker } from "@/features/engines/EnginePicker";
import { ModelPicker } from "@/features/models/ModelPicker";
import { notify, notifyProblem } from "@/components/noticeStore";
import { setTheme, type Theme, useTheme } from "@/shell/theme";
import { TopBar } from "@/shell/TopBar";

import { About } from "./About";
import { Keys } from "./Keys";
import styles from "./SettingsPage.module.css";
import { SoundSettings } from "./SoundSettings";

export function SettingsPage() {
  const config = useQuery(queries.config());
  return (
    <>
      <TopBar />
      <main className={styles.page}>
        <h1>Settings</h1>
        <div className={styles.sheet}>
          <Appearance />
          <Loaded query={config} what="your settings">
            {(settings) => <ServerSettings settings={settings} />}
          </Loaded>
          <About />
        </div>
      </main>
    </>
  );
}

function Appearance() {
  const theme = useTheme();
  return (
    <section className={styles.section}>
      <Choice<Theme>
        legend="Appearance"
        value={theme}
        onChange={setTheme}
        options={[
          { value: "system", label: "Same as this computer" },
          { value: "light", label: "Light" },
          { value: "dark", label: "Dark" },
        ]}
      />
    </section>
  );
}

/** Everything the server remembers. Only what changed is sent. */
function ServerSettings({ settings }: { settings: ConfigView }) {
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (changes: ConfigUpdate) => api.put<ConfigView>("/config", changes),
    onSuccess: (saved) => {
      client.setQueryData(queries.config().queryKey, saved);
      // A new key makes engines and models available.
      void client.invalidateQueries({ queryKey: queries.engines().queryKey });
      void client.invalidateQueries({ queryKey: queries.providers().queryKey });
      notify("Settings saved.");
    },
    onError: notifyProblem,
  });
  const change = (changes: ConfigUpdate) => save.mutate(changes);
  return (
    <>
      <Keys keys={settings.keys} onSave={(keys) => save.mutateAsync({ keys })} />
      <section className={styles.section} aria-labelledby="first-reading">
        <h2 id="first-reading">First reading</h2>
        <p className={styles.soft}>Used for new books. You can choose differently for each book.</p>
        <ModelPicker
          value={{ provider: settings.llm_provider, model: settings.llm_model }}
          onChange={({ provider, model }) =>
            change({
              llm_provider: provider,
              llm_model: model,
              // The address belongs to the provider it was entered for.
              ...(provider === settings.llm_provider ? {} : { llm_base_url: "" }),
            })
          }
        />
      </section>
      <section className={styles.section}>
        <EnginePicker value={settings.engine} onChange={(engine) => change({ engine })} />
      </section>
      <SoundSettings settings={settings} onChange={change} />
    </>
  );
}
