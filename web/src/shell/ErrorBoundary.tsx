import { Component, type ReactNode } from "react";

import { Button } from "@/components/Button";
import { Problem } from "@/components/States";

import styles from "./ErrorBoundary.module.css";

interface ErrorBoundaryProps {
  /** A new value gives the page another chance, e.g. the address. */
  resetKey: string;
  children: ReactNode;
}

interface ErrorBoundaryState {
  error: Error | null;
  resetKey: string;
}

/** A mistake of ours must not leave an empty page. React only offers this as a class. */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  override state: ErrorBoundaryState = { error: null, resetKey: this.props.resetKey };

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { error };
  }

  static getDerivedStateFromProps(
    { resetKey }: ErrorBoundaryProps,
    state: ErrorBoundaryState,
  ): ErrorBoundaryState | null {
    return resetKey === state.resetKey ? null : { error: null, resetKey };
  }

  override render(): ReactNode {
    const { error } = this.state;
    if (!error) return this.props.children;
    return (
      <main className={styles.broken}>
        <Problem title="This page has a fault">
          Your book is safe on the server. Load the page again; if that does not help, please report
          this message: {error.message}
        </Problem>
        <Button look="solid" onClick={() => window.location.reload()}>
          Load the page again
        </Button>
      </main>
    );
  }
}
