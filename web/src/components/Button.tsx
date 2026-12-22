import type { ButtonHTMLAttributes, ReactNode } from "react";

import styles from "./Button.module.css";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /**
   * `go` is the green cue light: it makes a sound or sets work going. `solid` is the main
   * action of a page that does neither. There is at most one of these two in a group.
   */
  look?: "go" | "solid" | "outline" | "quiet";
  size?: "small" | "medium" | "large";
  icon?: ReactNode;
  busy?: boolean;
}

export function Button({
  look = "outline",
  size = "medium",
  icon,
  busy = false,
  className = "",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type="button"
      {...rest}
      aria-busy={busy || undefined}
      disabled={rest.disabled === true || busy}
      className={`${styles.button} ${styles[look]} ${styles[size]} ${className}`}
    >
      {icon}
      {children && <span>{children}</span>}
    </button>
  );
}

interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  icon: ReactNode;
}

/** A button without words; `label` is what it does. */
export function IconButton({ label, icon, className = "", ...rest }: IconButtonProps) {
  return (
    <button
      type="button"
      {...rest}
      aria-label={label}
      title={label}
      className={`${styles.icon} ${className}`}
    >
      {icon}
    </button>
  );
}
