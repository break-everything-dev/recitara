import { Link } from "wouter";

import type { Evidence } from "@/api/types";
import { chapterName, formatNumber } from "@/model/format";
import { useBook } from "@/shell/BookContext";

/** Where a quotation stands, as a way to go there. */
export function Place({ evidence }: { evidence: Evidence }) {
  const { id, chapters } = useBook();
  const { chapter: index, start } = evidence.span;
  const chapter = chapters.find((c) => c.index === index);
  const { line, page } = evidence.source;
  return (
    <Link href={`/books/${id}/script/${index + 1}?at=${start}`}>
      {chapterName(chapter?.title ?? "", index)},{" "}
      {page ? `page ${formatNumber(page)}` : `line ${formatNumber(line)}`}
    </Link>
  );
}
