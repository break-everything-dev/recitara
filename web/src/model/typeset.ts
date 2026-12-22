/**
 * Dresses plain punctuation for display: curly quotes and real dashes.
 *
 * Only the look changes. What is read aloud, and every offset, still refers to the text as
 * it is in the file. `before` is the character in front of the slice, which decides
 * whether a quotation mark opens or closes.
 */
export function typeset(text: string, before = ""): string {
  let previous = before;
  let result = "";
  for (const letter of text.replaceAll("--", "—")) {
    const opens = !previous || /[\s([{—–\-“‘"']/.test(previous);
    if (letter === '"') result += opens ? "“" : "”";
    else if (letter === "'") result += opens ? "‘" : "’";
    else result += letter;
    previous = letter;
  }
  return result;
}
