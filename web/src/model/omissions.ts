/** What is left out of the reading, and how to say why. */

import type { Omission, OmissionReason } from "@/api/types";

export const REASONS: Record<OmissionReason, { title: string; why: string }> = {
  licence_boilerplate: {
    title: "Licence text",
    why: "Legal notes added by the publisher of the file. They are not part of the book.",
  },
  table_of_contents: { title: "Table of contents", why: "Lists of chapters or pictures." },
  illustration: { title: "Captions of pictures", why: "They describe something you cannot see." },
  page_number: { title: "Page numbers", why: "Running heads and numbers of the printed pages." },
  footnote: { title: "Footnotes", why: "Notes would interrupt the story." },
  markup: { title: "Markup", why: "Codes that belong to the file, not to the text." },
  title_page: { title: "Title page", why: "Title, author and publisher, as printed in the book." },
  skipped_file: {
    title: "Files that could not be read",
    why: "They were among the files you chose. Convert them to text or EPUB to include them.",
  },
  transcriber_note: {
    title: "Notes by the transcriber",
    why: "Written by whoever typed the book.",
  },
  excluded_by_user: { title: "Left out by you", why: "Chapters you chose not to have read." },
};

export function groupOmissions(omissions: readonly Omission[]): [OmissionReason, Omission[]][] {
  const groups = Map.groupBy(omissions, (omission) => omission.reason);
  return [...groups].toSorted(([, a], [, b]) => b.length - a.length);
}
