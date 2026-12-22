import { X } from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";

import { IconButton } from "@/components/Button";

import styles from "./LineEditor.module.css";

interface NoteFrameProps {
  /** The line or the words in the text that this note belongs to. */
  anchor: string;
  /** What the note is for; read out, and shown unless `head` takes its place. */
  label: string;
  head?: ReactNode;
  onClose: () => void;
  children: ReactNode;
}

/** A note that is being written: next to its place in the text, or a sheet on small screens. */
export function NoteFrame({ anchor, label, head, onClose, children }: NoteFrameProps) {
  const box = useRef<HTMLElement>(null);

  // Lines near the bottom of the window would open their note below the edge.
  useEffect(() => {
    box.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, []);

  useEffect(() => {
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [onClose]);

  return (
    <section ref={box} data-note={anchor} className={styles.editor} aria-label={label}>
      <header>
        {head ?? <h2 className={styles.title}>{label}</h2>}
        <IconButton label="Close" icon={<X aria-hidden />} onClick={onClose} />
      </header>
      {children}
    </section>
  );
}
