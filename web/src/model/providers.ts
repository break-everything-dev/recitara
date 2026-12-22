/** How the ways to have a book read first are presented. */

import type { ProviderEntry } from "@/api/types";

/** The provider id with which the server reads by rules only. */
export const NO_MODEL = "none";
/** The provider id with which a person carries questions to a chat window. */
export const BY_HAND = "relay";

export function describeProvider({ id, name, note }: ProviderEntry): {
  label: string;
  hint: string;
} {
  if (id !== BY_HAND) return { label: name, hint: note };
  return {
    label: "By hand, with a chat you already have",
    hint: "You copy each question into ChatGPT, Claude or any other chat and paste the answer back. No key needed.",
  };
}

/** Servers of your own have an address; well-known services do not need one. */
export const hasOwnAddress = ({ id }: ProviderEntry): boolean =>
  id === "openai-compatible" || id === "ollama";

/** Whoever carries the questions decides which model answers them. */
export const hasModels = ({ id }: ProviderEntry): boolean => id !== BY_HAND;
