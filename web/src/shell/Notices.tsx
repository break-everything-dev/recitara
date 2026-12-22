import { X } from "lucide-react";

import { IconButton } from "@/components/Button";

import { dismiss, useNotices } from "./noticeStore";
import styles from "./Notices.module.css";

export function Notices() {
  const notices = useNotices();
  return (
    <div className={styles.stack} role="status" aria-live="polite">
      {notices.map((notice) => (
        <div key={notice.id} className={styles.notice} data-tone={notice.tone}>
          <p>{notice.text}</p>
          <IconButton label="Dismiss" icon={<X aria-hidden />} onClick={() => dismiss(notice.id)} />
        </div>
      ))}
    </div>
  );
}
