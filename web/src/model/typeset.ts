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

/**
 * Turns a position in typeset text back into one in the plain text it was made from. Only
 * dashes change their length: two characters become one.
 */
export function plainOffset(text: string, shown: number): number {
  let offset = 0;
  for (let count = 0; count < shown && offset < text.length; count += 1) {
    offset += text.startsWith("--", offset) ? 2 : 1;
  }
  return offset;
}
