import { TopBar } from "@/shell/TopBar";

import { FromFiles } from "./FromFiles";
import { FromGutenberg } from "./FromGutenberg";
import styles from "./NewBookPage.module.css";

export function NewBookPage() {
  return (
    <>
      <TopBar />
      <main className={styles.page}>
        <h1>New audiobook</h1>
        <div className={styles.ways}>
          <FromFiles />
          <FromGutenberg />
        </div>
      </main>
    </>
  );
}
