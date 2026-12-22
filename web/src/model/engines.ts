/** How speech engines are presented. */

import type { EngineEntry, EngineSpeed, EngineTier } from "@/api/types";

export const FAMILIES: { tier: EngineTier; title: string; about: string }[] = [
  {
    tier: "local",
    title: "On this computer",
    about: "Natural voices, free to use, and your book stays with you.",
  },
  {
    tier: "remote",
    title: "Online services",
    about: "The most expressive voices. The text is sent to the service, and it costs money.",
  },
  {
    tier: "classic",
    title: "Classic computer voices",
    about: "They sound like machines but run on anything. Good for a quick check.",
  },
];

export const SPEEDS: Record<Exclude<EngineSpeed, "">, string> = {
  fast: "Quick",
  steady: "Medium speed",
  slow: "Slow",
};

/** The server lists engines by merit. One recommendation helps; five are none. */
export const recommendedEngine = (engines: readonly EngineEntry[]): EngineEntry | undefined =>
  engines[0];

/** The engines of a family, those that are ready first, otherwise in the server's order. */
export const enginesOf = (engines: readonly EngineEntry[], tier: EngineTier): EngineEntry[] =>
  engines
    .filter((e) => e.info.tier === tier)
    .toSorted((a, b) => Number(b.status.available) - Number(a.status.available));

/** The engine "auto" stands for: the first one that is ready, in the server's order. */
export const automaticEngine = (engines: readonly EngineEntry[]): EngineEntry | undefined =>
  engines.find((e) => e.status.available);

/** The server names this command when it can install an engine by itself. */
const INSTALL = "recitara engines install";

export const canInstall = ({ status }: EngineEntry): boolean =>
  !status.available && status.fix.startsWith(INSTALL);
