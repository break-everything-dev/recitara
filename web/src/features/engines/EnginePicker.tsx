import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { api, at } from "@/api/client";
import { followJob } from "@/api/jobs";
import { queries } from "@/api/queries";
import type { EngineEntry, Job } from "@/api/types";
import { Button } from "@/components/Button";
import { JobStatus } from "@/components/JobStatus";
import { Loaded, Problem } from "@/components/States";
import { ServerAddress } from "@/features/settings/ServerAddress";
import { WhereKeysAre } from "@/features/settings/WhereKeysAre";
import {
  automaticEngine,
  canInstall,
  enginesOf,
  FAMILIES,
  recommendedEngine,
  speedOf,
} from "@/model/engines";
import { formatSize } from "@/model/format";
import { isActive } from "@/model/jobProgress";

import styles from "./EnginePicker.module.css";

const AUTOMATIC = "auto";

interface EnginePickerProps {
  /** An engine id, or "auto". */
  value: string;
  onChange: (engine: string) => void;
}

/** Which program does the talking. */
export function EnginePicker({ value, onChange }: EnginePickerProps) {
  const engines = useQuery(queries.engines());
  const name = useId();
  const [open, setOpen] = useState(false);
  return (
    <fieldset className={styles.engines}>
      <legend>Where the voices come from</legend>
      <Loaded query={engines} what="the speech engines">
        {(list) => {
          const chosen = list.find((engine) => engine.info.id === value);
          return open ? (
            <>
              <Automatic
                name={name}
                engine={automaticEngine(list)}
                checked={value === AUTOMATIC}
                onChoose={() => onChange(AUTOMATIC)}
              />
              {FAMILIES.map(({ tier, title, about }) => (
                <section key={tier} aria-label={title}>
                  <h3>{title}</h3>
                  <p className={styles.about}>{about}</p>
                  <ul>
                    {enginesOf(list, tier).map((engine) => (
                      <EngineRow
                        key={engine.info.id}
                        name={name}
                        engine={engine}
                        recommended={engine === recommendedEngine(list)}
                        checked={value === engine.info.id}
                        onChoose={() => onChange(engine.info.id)}
                      />
                    ))}
                  </ul>
                </section>
              ))}
            </>
          ) : (
            <Chosen
              engine={chosen ?? automaticEngine(list)}
              automatic={!chosen}
              onOpen={() => setOpen(true)}
            />
          );
        }}
      </Loaded>
    </fieldset>
  );
}

interface ChosenProps {
  engine: EngineEntry | undefined;
  /** Recitara chose it, not the user. */
  automatic: boolean;
  onOpen: () => void;
}

/** The one engine that is used. The dozen others would only be in the way. */
function Chosen({ engine, automatic, onOpen }: ChosenProps) {
  return (
    <div className={styles.chosen}>
      <div>
        <p className={styles.name}>{engine?.info.name ?? "No voices are ready yet"}</p>
        <p className={styles.summary}>
          {engine
            ? `${automatic ? "The best one that is ready. " : ""}${engine.info.summary}`
            : "Look at the list and install one. Some are quick to get."}
        </p>
        {engine && !engine.status.available && (
          <p className={styles.missing}>{engine.status.reason}</p>
        )}
      </div>
      <Button onClick={onOpen}>{engine ? "Choose another" : "Show the list"}</Button>
    </div>
  );
}

interface RowProps {
  name: string;
  checked: boolean;
  onChoose: () => void;
}

function Automatic({
  name,
  engine,
  checked,
  onChoose,
}: RowProps & { engine?: EngineEntry | undefined }) {
  return (
    <label className={styles.engine} data-chosen={checked || undefined}>
      <input type="radio" name={name} checked={checked} onChange={onChoose} />
      <span className={styles.name}>Choose for me</span>
      <span className={styles.summary}>
        {engine
          ? `Takes the best one that is ready, at the moment ${engine.info.name}.`
          : "No voices are ready yet. Install one below."}
      </span>
    </label>
  );
}

interface EngineRowProps extends RowProps {
  engine: EngineEntry;
  recommended: boolean;
}

function EngineRow({ name, engine, recommended, checked, onChoose }: EngineRowProps) {
  const { info, status } = engine;
  const speed = speedOf(info);
  return (
    <li className={styles.engine} data-chosen={checked || undefined}>
      <input
        type="radio"
        id={`${name}-${info.id}`}
        name={name}
        checked={checked}
        disabled={!status.available}
        onChange={onChoose}
      />
      <label htmlFor={`${name}-${info.id}`} className={styles.name}>
        {info.name}
      </label>
      <span className={styles.badges}>
        {recommended && <span className={styles.recommended}>Recommended</span>}
        {info.tested && <span>Tested</span>}
        {speed && <span>{speed}</span>}
        {info.needs_gpu && <span>Needs a graphics card</span>}
      </span>
      <div className={styles.summary}>
        <p>{info.summary}</p>
        {info.recommended_for && <p>Best for: {info.recommended_for}</p>}
        <p>Licence: {info.licence}</p>
        {info.id === OWN_SERVER && <SpeechAddress />}
        {!status.available && info.id !== OWN_SERVER && <HowToGet engine={engine} />}
      </div>
    </li>
  );
}

/** The engine that is a server of the user's own. */
const OWN_SERVER = "openai-compatible";

function SpeechAddress() {
  const { data } = useQuery(queries.config());
  if (!data) return null;
  return (
    <ServerAddress
      key={data.speech_base_url}
      label="Address of the speech server"
      placeholder="http://localhost:8880/v1"
      value={data.speech_base_url}
      asSettings={(speech_base_url) => ({ speech_base_url })}
    />
  );
}

/** What stands between the user and this engine, and the way there. */
function HowToGet({ engine }: { engine: EngineEntry }) {
  const { info, status } = engine;
  const client = useQueryClient();
  const jobs = useQuery({ ...queries.jobs(info.id), enabled: canInstall(engine) });
  const job = jobs.data?.[0];
  const running = job && isActive(job) ? job.id : null;
  const [ended, setEnded] = useState("");

  const install = useMutation({
    mutationFn: () => api.post<Job>(at`/engines/${info.id}/install`),
    onSuccess: (started) => client.setQueryData(queries.jobs(info.id).queryKey, [started]),
  });

  useEffect(() => {
    if (!running) return;
    return followJob(running, (latest) => {
      client.setQueryData(queries.jobs(info.id).queryKey, [latest]);
      if (!isActive(latest)) {
        setEnded(latest.id);
        void client.invalidateQueries({ queryKey: queries.engines().queryKey });
      }
    });
  }, [client, info.id, running]);

  // A failure from another day is no news.
  if (job && (running || (job.state === "failed" && job.id === ended))) {
    return (
      <div className={styles.install}>
        <JobStatus job={job} />
        {!running && <Button onClick={() => install.mutate()}>Try to install it again</Button>}
      </div>
    );
  }
  if (canInstall(engine)) {
    return (
      <div className={styles.install}>
        {install.error && <Problem title="It was not installed">{install.error.message}</Problem>}
        <Button
          size="small"
          icon={<Download aria-hidden />}
          busy={install.isPending}
          onClick={() => install.mutate()}
        >
          {`Install ${info.name}`}
          {info.download_mb > 0 && `, ${formatSize(info.download_mb * 1_000_000)}`}
        </Button>
      </div>
    );
  }
  return (
    <p className={styles.missing}>
      {status.reason}{" "}
      {info.tier === "remote" ? (
        <>
          Add it <WhereKeysAre />.
        </>
      ) : (
        status.fix
      )}
    </p>
  );
}
