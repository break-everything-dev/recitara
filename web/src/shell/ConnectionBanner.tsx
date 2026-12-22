import { Unplug } from "lucide-react";

import { useServerAnswering } from "@/api/connection";

import styles from "./ConnectionBanner.module.css";

export function ConnectionBanner() {
  const answering = useServerAnswering();
  return (
    <div role="status">
      {!answering && (
        <p className={styles.banner}>
          <Unplug aria-hidden />
          <span>
            <strong>Recitara is not answering.</strong> It may have been closed. Start it again, and
            this page carries on by itself.
          </span>
        </p>
      )}
    </div>
  );
}
