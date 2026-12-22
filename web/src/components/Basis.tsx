import { EqualApproximately, Minus, PencilLine } from "lucide-react";
import type { ReactNode } from "react";

import type { Attributed, Basis, Evidence } from "@/api/types";
import { BASIS_WORDS } from "@/model/basis";
import { typeset } from "@/model/typeset";

import styles from "./Basis.module.css";

const SYMBOLS = { inferred: EqualApproximately, user: PencilLine, default: Minus };

function BasisSymbol({ basis }: { basis: Basis }) {
  if (basis === "documented") {
    return (
      <span aria-hidden className={styles.quoteMark}>
        ”
      </span>
    );
  }
  const Symbol = SYMBOLS[basis];
  return <Symbol aria-hidden className={styles.symbol} />;
}

/** "From the book", "Inferred", "Your choice" or "Not stated", with its sign. */
export function BasisLabel({ basis }: { basis: Basis }) {
  return (
    <span className={styles.label} data-basis={basis}>
      <BasisSymbol basis={basis} />
      <span className={styles.words}>{BASIS_WORDS[basis].label}</span>
    </span>
  );
}

/**
 * Words underlined the way their origin demands; the legend on the cast page explains it.
 * Most of what we know is inferred, so that stays quiet and the exceptions carry a sign.
 */
export function Marked({ basis, children }: { basis: Basis; children: string }) {
  const lastWord = children.lastIndexOf(" ") + 1;
  return (
    <span className={styles.marked} data-basis={basis}>
      {children.slice(0, lastWord)}
      <span className={styles.together}>
        {children.slice(lastWord)}
        {(basis === "documented" || basis === "user") && <BasisSymbol basis={basis} />}
      </span>
      <span className="visually-hidden"> ({BASIS_WORDS[basis].label.toLowerCase()})</span>
    </span>
  );
}

interface EvidenceNoteProps {
  known: Pick<Attributed<unknown>, "basis" | "reason" | "evidence">;
  /** How to say where a quotation stands, e.g. "Chapter IV, line 312". */
  place: (evidence: Evidence) => ReactNode;
}

/** Why we believe something: the quotation, the reasoning, or the plain truth. */
export function EvidenceNote({ known, place }: EvidenceNoteProps) {
  const { basis, reason, evidence } = known;
  return (
    <div className={styles.note}>
      {evidence.map((item) => (
        <figure key={`${item.span.chapter}-${item.span.start}`}>
          <blockquote>“{typeset(item.quote)}”</blockquote>
          <figcaption>{place(item)}</figcaption>
        </figure>
      ))}
      {reason && <p>{reason}</p>}
      {evidence.length === 0 && !reason && <p>{BASIS_WORDS[basis].meaning}</p>}
    </div>
  );
}
