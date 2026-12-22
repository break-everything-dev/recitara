import { useDeferredValue, useMemo } from "react";

import { TextField } from "@/components/Fields";
import { previewPattern } from "@/model/chapterPattern";
import { count, formatNumber } from "@/model/format";

import styles from "./NewBookPage.module.css";

interface PatternFieldProps {
  value: string;
  onChange: (value: string) => void;
  /** Text of the chosen file, or empty if only the server can read it. */
  text: string;
}

/** For files whose chapters cannot be detected: a pattern, and what it would find. */
export function PatternField({ value, onChange, text }: PatternFieldProps) {
  const pattern = useDeferredValue(value);
  const { error, matches } = useMemo(() => previewPattern(text, pattern), [text, pattern]);
  return (
    <div>
      <TextField
        label="Chapters begin with"
        spellCheck={false}
        autoCapitalize="off"
        value={value}
        error={error}
        placeholder="Found automatically"
        hint={
          <>
            Only for books whose chapters are not recognised. A regular expression for the heading
            line, such as <code>^Letter \d+</code> or <code>^[IVX]+\.</code>
          </>
        }
        onChange={(event) => onChange(event.target.value)}
      />
      {pattern && !error && (
        <div className={styles.preview} role="status" style={{ marginTop: "var(--gap-3)" }}>
          {text ? (
            <strong>
              {matches.length > 0
                ? `Finds ${count(matches.length, "chapter")} in this file`
                : "Finds no chapter in this file"}
            </strong>
          ) : (
            "You will see the chapters after the book has been added."
          )}
          {matches.length > 0 && (
            <ol>
              {matches.map((match) => (
                <li key={match.line}>
                  <span>line {formatNumber(match.line)}</span>
                  <span>{match.text}</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </div>
  );
}
