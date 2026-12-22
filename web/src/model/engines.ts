/** How speech engines are presented. */

import type { EngineEntry, EngineInfo, EngineTier } from "@/api/types";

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

/** How long recording takes compared with listening, on a computer without a graphics card. */
export function speedOf({ realtime_factor: factor }: EngineInfo): string {
  if (typeof factor !== "number") return "";
  if (factor < 0.2) return "Quick";
  return factor < 1.5 ? "Medium speed" : "Slow without a graphics card";
}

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
