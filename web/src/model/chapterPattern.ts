/** Shows what a chapter pattern would find, before anything is uploaded. */

export interface PatternPreview {
  error: string;
  /** The headings found, in order. */
  matches: { line: number; text: string }[];
}

/** Python and JavaScript write a few things differently; translate what people really use. */
function toRegExp(pattern: string): RegExp {
  const flags = /^\(\?([ims]+)\)/.exec(pattern);
  const body = pattern.slice(flags?.[0].length ?? 0).replaceAll("(?P<", "(?<");
  return new RegExp(body, `u${flags?.[1] ?? ""}`);
}

/**
 * Applies a pattern the way the reader of books does: to the first line of every block of
 * text that follows an empty line.
 */
export function previewPattern(text: string, pattern: string): PatternPreview {
  if (!pattern.trim()) return { error: "", matches: [] };
  let expression: RegExp;
  try {
    expression = toRegExp(pattern);
  } catch {
    return {
      error: "This pattern is not complete yet. Check brackets and backslashes.",
      matches: [],
    };
  }
  const lines = text.split(/\r\n|\r|\n/);
  const matches = lines.flatMap((line, index) => {
    const opensBlock = index === 0 || !lines[index - 1]?.trim();
    return opensBlock && line.trim() && expression.test(line.trim())
      ? [{ line: index + 1, text: line.trim() }]
      : [];
  });
  return { error: "", matches };
}
