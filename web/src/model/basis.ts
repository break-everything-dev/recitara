import type { Attributed, Basis } from "@/api/types";

/** How we say where a piece of knowledge comes from. */
export const BASIS_WORDS: Record<Basis, { label: string; meaning: string }> = {
  documented: { label: "From the book", meaning: "The book says so, and we found the place." },
  inferred: { label: "Inferred", meaning: "Worked out from what the book says, with a reason." },
  user: { label: "Your choice", meaning: "You decided. Another reading leaves it alone." },
  default: { label: "Not stated", meaning: "The book gives no hint, so a neutral value is used." },
};

/** Changes a value the way a person does: from now on it is theirs. */
export function chosen<T>(value: T): Attributed<T> {
  return { value, basis: "user", confidence: 1, reason: "", evidence: [] };
}
