import styles from "./Progress.module.css";

interface ProgressProps {
  label: string;
  /** From 0 to 1, or `null` while the size of the task is unknown. */
  value: number | null;
}

export function Progress({ label, value }: ProgressProps) {
  const percent = value === null ? null : Math.round(value * 100);
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent ?? undefined}
      className={styles.track}
      data-unknown={percent === null || undefined}
    >
      <div style={{ width: `${percent ?? 30}%` }} />
    </div>
  );
}
