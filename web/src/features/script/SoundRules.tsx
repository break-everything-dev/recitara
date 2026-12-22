import { Link } from "wouter";

import { useBook } from "@/shell/BookContext";

import styles from "./SoundField.module.css";

/** The small print of changing a sound. */
export function SoundRules() {
  const { id, project } = useBook();
  if (!project.settings.soundscape.enabled) {
    return (
      <p className={styles.hint}>
        Background sounds are switched off for this book.{" "}
        <Link href={`/books/${id}/make`}>Switch them on</Link>
      </p>
    );
  }
  return (
    <p className={styles.hint}>
      Another reading of the book leaves all sounds of this chapter alone once you have changed one.
    </p>
  );
}
