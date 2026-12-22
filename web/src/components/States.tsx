import type { UseQueryResult } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { ServerGoneError } from "@/api/client";

import { Button } from "./Button";
import styles from "./States.module.css";

export function Loading({ children }: { children: string }) {
  return (
    <p role="status" className={styles.loading}>
      {children}
    </p>
  );
}

interface ProblemProps {
  title: string;
  children?: ReactNode;
  retry?: () => void;
}

export function Problem({ title, children, retry }: ProblemProps) {
  return (
    <div role="alert" className={styles.problem}>
      <TriangleAlert aria-hidden />
      <div>
        <p className={styles.problemTitle}>{title}</p>
        {children && <p>{children}</p>}
        {retry && (
          <Button size="small" onClick={retry}>
            Try again
          </Button>
        )}
      </div>
    </div>
  );
}

interface EmptyProps {
  title: string;
  children: ReactNode;
  action?: ReactNode;
}

/** A page with nothing on it yet: says what belongs here and how to get it. */
export function Empty({ title, children, action }: EmptyProps) {
  return (
    <section className={styles.empty}>
      <h1>{title}</h1>
      <p>{children}</p>
      {action}
    </section>
  );
}

interface LoadedProps<T> {
  query: UseQueryResult<T>;
  /** Completes "Fetching …" and "Could not fetch …". */
  what: string;
  children: (data: T) => ReactNode;
}

/** Shows data once it is there, and the truth until then. */
export function Loaded<T>({ query, what, children }: LoadedProps<T>) {
  if (query.data !== undefined) return children(query.data);
  // The banner at the top already explains this one.
  if (query.error instanceof ServerGoneError) return <Loading>Waiting for Recitara</Loading>;
  if (query.error) {
    return (
      <Problem title={`Could not fetch ${what}`} retry={() => void query.refetch()}>
        {query.error.message}
      </Problem>
    );
  }
  return <Loading>{`Fetching ${what}`}</Loading>;
}
