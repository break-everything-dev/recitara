/** Short messages that confirm what just happened. */

import { useSyncExternalStore } from "react";

/** One thing to do about a notice, usually to take back what it says. */
export interface NoticeAction {
  label: string;
  run: () => void;
}

export interface Notice {
  id: number;
  text: string;
  tone: "plain" | "problem";
  action?: NoticeAction | undefined;
}

const VISIBLE_MS = { plain: 5000, problem: 12000 };
/** Somebody has to read the sentence, understand it and find the button. */
const VISIBLE_WITH_ACTION_MS = 10000;

let notices: readonly Notice[] = [];
let nextId = 1;
const watchers = new Set<() => void>();

function set(value: readonly Notice[]): void {
  notices = value;
  watchers.forEach((watcher) => watcher());
}

export const dismiss = (id: number): void => set(notices.filter((notice) => notice.id !== id));

function show(notice: Omit<Notice, "id">): void {
  const id = nextId++;
  set([...notices.filter(({ text }) => text !== notice.text), { ...notice, id }]);
  setTimeout(() => dismiss(id), notice.action ? VISIBLE_WITH_ACTION_MS : VISIBLE_MS[notice.tone]);
}

export const notify = (text: string, action?: NoticeAction): void =>
  show({ text, tone: "plain", action });

/** For the `onError` of anything the user started. */
export const notifyProblem = (error: Error): void => show({ text: error.message, tone: "problem" });

export const useNotices = (): readonly Notice[] =>
  useSyncExternalStore(
    (watcher) => {
      watchers.add(watcher);
      return () => watchers.delete(watcher);
    },
    () => notices,
  );
