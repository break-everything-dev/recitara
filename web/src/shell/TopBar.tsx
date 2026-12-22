import { Plus, Settings } from "lucide-react";
import { Link, useLocation } from "wouter";

import styles from "./TopBar.module.css";

/** The head of every page that is not about one particular book. */
export function TopBar() {
  const [location] = useLocation();
  const here = (path: string) => (location === path ? "page" : undefined);
  return (
    <header className={styles.bar}>
      <Link href="/" className={styles.name} aria-current={here("/")}>
        Recitara
      </Link>
      <nav aria-label="Main">
        <Link
          href="/settings"
          aria-label="Settings"
          className={`${styles.link} ${styles.settings}`}
          aria-current={here("/settings")}
        >
          <Settings aria-hidden />
          <span>Settings</span>
        </Link>
        {location !== "/new" && (
          <Link href="/new" className={`${styles.link} ${styles.new}`}>
            <Plus aria-hidden />
            New audiobook
          </Link>
        )}
      </nav>
    </header>
  );
}
