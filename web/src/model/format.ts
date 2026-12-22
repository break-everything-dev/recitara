/** Numbers, times and dates in plain words. */

const number = new Intl.NumberFormat("en-GB");

export const formatNumber = (value: number): string => number.format(value);

/** `count(1, "line")` is "1 line", `count(3, "voice")` is "3 voices". */
export function count(value: number, one: string, many = `${one}s`): string {
  return `${formatNumber(value)} ${value === 1 ? one : many}`;
}

/** Length of a recording: "48 sec", "12 min", "3 h 05 min". */
export function formatLength(seconds: number): string {
  const total = Math.round(seconds);
  if (total < 60) return `${total} sec`;
  const minutes = Math.round(total / 60);
  if (minutes < 60) return `${minutes} min`;
  return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;
}

/** Position in a recording: "0:07", "12:40", "1:02:03". */
export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = String(total % 60).padStart(2, "0");
  return hours > 0 ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}

export function formatSize(bytes: number): string {
  if (bytes < 1_000_000) return `${Math.max(1, Math.round(bytes / 1000))} kB`;
  if (bytes < 1_000_000_000) return `${Math.round(bytes / 1_000_000)} MB`;
  return `${(bytes / 1_000_000_000).toFixed(1)} GB`;
}

export const formatPercent = (share: number): string => `${Math.round(share * 100)} %`;

const WORDS_PER_MINUTE = 155;

/** Roughly how long a text takes to read aloud. */
export const estimateLength = (words: number): number => (words / WORDS_PER_MINUTE) * 60;

/** Joins words as a sentence would: "warm, dark and soft". */
export function list(words: readonly string[]): string {
  if (words.length < 2) return words[0] ?? "";
  return `${words.slice(0, -1).join(", ")} and ${words.at(-1) ?? ""}`;
}

export const capitalise = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

const ONLY_A_NUMBER = /^(?:[ivxlcdm]+|\d+)\.?$/i;

/** A chapter that is only called "IV" needs the word "Chapter" to make sense in a sentence. */
export function chapterName(title: string, index: number): string {
  const trimmed = title.trim();
  if (!trimmed) return `Chapter ${index + 1}`;
  return ONLY_A_NUMBER.test(trimmed) ? `Chapter ${trimmed.replace(/\.$/, "")}` : trimmed;
}
