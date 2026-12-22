/** Chooses the binding of a book that has no cover of its own. */

/** Book cloth. Every ground carries white text at 7:1 or better. */
const CLOTHS = [
  { name: "bottle", ground: "#1f4d3f", second: "#e8b84a" },
  { name: "tobacco", ground: "#5c3d1e", second: "#9fd0c0" },
  { name: "prussian", ground: "#1f3b66", second: "#f2c14e" },
  { name: "oxblood", ground: "#6e2233", second: "#f3b7a4" },
  { name: "petrol", ground: "#17505c", second: "#f29f7c" },
  { name: "aubergine", ground: "#4a2a55", second: "#f0a58f" },
  { name: "moss", ground: "#45501f", second: "#f1d28a" },
  { name: "slate", ground: "#39405a", second: "#f0b0b8" },
] as const;

/**
 * Punctuation is how print tells a reader what to do with their voice, so that is what
 * the covers show. The three numbers place each mark: its size, and the shift from the
 * bottom right corner, in per cent of the width of the cover.
 */
const MARKS = [
  { mark: "“", size: 165, right: -10, bottom: -94 },
  { mark: "?", size: 105, right: 7, bottom: 2 },
  { mark: ";", size: 100, right: 14, bottom: 20 },
  { mark: "*", size: 170, right: -6, bottom: -52 },
  { mark: "&", size: 104, right: -9, bottom: 0 },
  { mark: ",", size: 190, right: 1, bottom: 30 },
  { mark: "”", size: 165, right: -10, bottom: -99 },
  { mark: ":", size: 112, right: 13, bottom: 2 },
] as const;

export interface Binding {
  ground: string;
  second: string;
  mark: (typeof MARKS)[number];
}

/** Same title, same binding, on every machine. */
export function bindingFor(title: string): Binding {
  // FNV-1a, with a final stir so that the low digits depend on every letter.
  let hash = 2166136261;
  for (const letter of title.toLowerCase()) hash = Math.imul(hash ^ letter.charCodeAt(0), 16777619);
  hash = Math.imul(hash ^ (hash >>> 15), 2246822507);
  hash = (hash ^ (hash >>> 13)) >>> 0;
  const cloth = CLOTHS[hash % CLOTHS.length] ?? CLOTHS[0];
  const mark = MARKS[(hash >>> 9) % MARKS.length] ?? MARKS[0];
  return { ground: cloth.ground, second: cloth.second, mark };
}

/**
 * The largest size, in per cent of the cover's width, at which the title still fits: the
 * longest word on one line, and all lines in the upper half.
 */
export function titleSize(title: string): number {
  const longest = Math.max(...title.split(/[\s-]+/).map((word) => word.length));
  return Math.min(16, 128 / longest, Math.sqrt(8600 / title.length));
}

/** "Frankenstein; Or, The Modern Prometheus" becomes a title and a subtitle. */
export function splitTitle(title: string): [string, string] {
  const match = /^(.{3,60}?)(?:;\s*|:\s+)(.+)$/.exec(title);
  return match?.[1] && match[2] ? [match[1], match[2]] : [title, ""];
}
