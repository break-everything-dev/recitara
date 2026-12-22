import type { CSSProperties } from "react";

import { at } from "@/api/client";
import type { ProjectSummary } from "@/api/types";
import { bindingFor, splitTitle, titleSize } from "@/model/cover";

import styles from "./Cover.module.css";

interface CoverProps {
  book: Pick<ProjectSummary, "id" | "title" | "author" | "has_cover" | "updated_at">;
}

/** The cover of a book, or a binding made from its title. Decorative: say the title nearby. */
export function Cover({ book }: CoverProps) {
  if (book.has_cover) {
    const source = `/api${at`/projects/${book.id}/cover`}?v=${encodeURIComponent(book.updated_at ?? "")}`;
    return <img className={styles.cover} src={source} alt="" />;
  }
  const { ground, second, mark } = bindingFor(book.title);
  const [title, subtitle] = splitTitle(book.title);
  return (
    <div
      aria-hidden
      className={`${styles.cover} ${styles.made}`}
      style={{ "--cloth": ground, "--cloth-second": second }}
    >
      <span
        className={styles.mark}
        style={{ "--size": mark.size, "--right": mark.right, "--bottom": mark.bottom }}
      >
        {mark.mark}
      </span>
      <span className={styles.title} style={{ "--size": titleSize(title) }}>
        {title}
      </span>
      {subtitle && <span className={styles.subtitle}>{subtitle}</span>}
      {book.author && <span className={styles.author}>{book.author}</span>}
    </div>
  );
}

/** Gives a page the colours of its book. */
export function bindingStyle(title: string): CSSProperties {
  const { ground, second } = bindingFor(title);
  return { "--cloth": ground, "--cloth-second": second };
}
