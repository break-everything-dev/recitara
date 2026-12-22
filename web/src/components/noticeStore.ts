/** Short messages that confirm what just happened. */

import { useSyncExternalStore } from "react";

export interface Notice {
  id: number;
  text: string;
  tone: "plain" | "problem";
}

const VISIBLE_MS = { plain: 5000, problem: 12000 };

let notices: readonly Notice[] = [];
let nextId = 1;
const watchers = new Set<() => void>();

function set(value: readonly Notice[]): void {
  notices = value;
  watchers.forEach((watcher) => watcher());
}

export const dismiss = (id: number): void => set(notices.filter((notice) => notice.id !== id));

export function notify(text: string, tone: Notice["tone"] = "plain"): void {
  const id = nextId++;
  set([...notices.filter((notice) => notice.text !== text), { id, text, tone }]);
  setTimeout(() => dismiss(id), VISIBLE_MS[tone]);
}

/** For the `onError` of anything the user started. */
export const notifyProblem = (error: Error): void => notify(error.message, "problem");

export const useNotices = (): readonly Notice[] =>
  useSyncExternalStore(
    (watcher) => {
      watchers.add(watcher);
      return () => watchers.delete(watcher);
    },
    () => notices,
  );
