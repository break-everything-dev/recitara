/** Runs the whole app against the mock server, without a browser or a network. */

import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import { MockServer } from "@mock/server";
import type { Scenario } from "@mock/state";
import { App } from "@/App";

/** Server-sent events, read from the mock server's stream. */
function eventSourceFor(server: MockServer) {
  return class {
    onmessage: ((event: MessageEvent<string>) => void) | null = null;
    private open = true;

    constructor(url: string) {
      void this.listen(url);
    }

    close(): void {
      this.open = false;
    }

    private async listen(url: string): Promise<void> {
      const { body } = await server.handle(new Request(new URL(url, "http://mock")));
      const reader = body?.pipeThrough(new TextDecoderStream()).getReader();
      for (;;) {
        const chunk = await reader?.read();
        if (!chunk || chunk.done || !this.open) return;
        // Several events can arrive in one piece, as on a real connection.
        for (const event of chunk.value.split("\n\n").filter(Boolean)) {
          this.onmessage?.(new MessageEvent("message", { data: event.replace(/^data: /, "") }));
        }
      }
    }
  };
}

interface Started {
  server: MockServer;
  user: ReturnType<typeof userEvent.setup>;
  /** Pulls the plug, or puts it back. */
  setOnline: (online: boolean) => void;
}

export function startApp(path: string, scenario: Scenario = "shelf", stepMs = 5): Started {
  const server = new MockServer(scenario, stepMs);
  let online = true;
  vi.stubGlobal("EventSource", eventSourceFor(server));
  vi.stubGlobal("fetch", (input: string, init?: RequestInit) =>
    online
      ? server.handle(new Request(new URL(input, "http://mock"), init))
      : Promise.reject(new TypeError("Failed to fetch")),
  );
  window.history.replaceState(null, "", path);
  render(<App />);
  return {
    server,
    user: userEvent.setup(),
    setOnline: (value) => {
      online = value;
    },
  };
}
