/**
 * Puts text on the clipboard and says whether that worked.
 *
 * Browsers offer their clipboard only to pages on this computer or behind HTTPS. Somebody
 * who opens Recitara from a tablet over the home network gets the old way instead.
 */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const field = document.createElement("textarea");
    field.value = text;
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.append(field);
    field.select();
    // Outdated, but nothing else works on such pages.
    // eslint-disable-next-line @typescript-eslint/no-deprecated
    const copied = document.execCommand("copy");
    field.remove();
    return copied;
  }
}
