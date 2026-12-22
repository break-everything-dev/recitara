import type { Omission } from "@/api/types";
import { formatNumber } from "@/model/format";
import { groupOmissions, REASONS } from "@/model/omissions";

import styles from "./TextPage.module.css";

export function Omissions({ omissions }: { omissions: Omission[] }) {
  if (omissions.length === 0) {
    return <p className={styles.soft}>Nothing. Everything in the file is part of the reading.</p>;
  }
  return (
    <>
      <p className={styles.soft}>
        These passages are in the file but do not belong to the story. Open a group to see the exact
        words.
      </p>
      {groupOmissions(omissions).map(([reason, group]) => (
        <details key={reason} className={styles.omissionGroup}>
          <summary>
            <span className={styles.omissionTitle}>{REASONS[reason].title}</span>
            <span className={styles.soft}>{formatNumber(group.length)}</span>
          </summary>
          <p className={styles.soft}>{REASONS[reason].why}</p>
          <ul>
            {group.map((omission) => (
              <li key={`${omission.source.file}-${omission.source.line}-${omission.text}`}>
                <span>{placeOf(omission)}</span>
                <q>{omission.text}</q>
              </li>
            ))}
          </ul>
        </details>
      ))}
    </>
  );
}

const placeOf = ({ source }: Omission) =>
  source.page ? `page ${formatNumber(source.page)}` : `line ${formatNumber(source.line)}`;
