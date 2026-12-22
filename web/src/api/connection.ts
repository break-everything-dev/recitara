/** Notices when the server goes away, and when it comes back. */

import { useSyncExternalStore } from "react";

const RETRY_MS = 2500;

let answering = true;
let timer: ReturnType<typeof setTimeout> | undefined;
const watchers = new Set<() => void>();
const returned = new Set<() => void>();

function change(value: boolean): void {
  if (answering === value) return;
  answering = value;
  watchers.forEach((watcher) => watcher());
  if (value) returned.forEach((callback) => callback());
}

async function knock(): Promise<void> {
  timer = undefined;
  const alive = await fetch("/api/health")
    .then((response) => response.ok)
    .catch(() => false);
  if (alive) change(true);
  else timer = setTimeout(() => void knock(), RETRY_MS);
}

export function reportServerGone(): void {
  change(false);
  timer ??= setTimeout(() => void knock(), RETRY_MS);
}

/** Calls back each time the server answers again. Returns a function that stops this. */
export function onServerReturn(callback: () => void): () => void {
  returned.add(callback);
  return () => returned.delete(callback);
}

export function useServerAnswering(): boolean {
  return useSyncExternalStore(
    (watcher) => {
      watchers.add(watcher);
      return () => watchers.delete(watcher);
    },
    () => answering,
  );
}
