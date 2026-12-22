import type { IncomingMessage, ServerResponse } from "node:http";
import { Readable } from "node:stream";
import type { ReadableStream as NodeReadableStream } from "node:stream/web";

import type { Plugin } from "vite";

import type * as Mock from "./server.ts";

function toRequest(message: IncomingMessage): Request {
  const method = message.method ?? "GET";
  const headers = new Headers();
  for (const [name, value] of Object.entries(message.headers)) {
    if (typeof value === "string") headers.set(name, value);
  }
  const hasBody = method !== "GET" && method !== "HEAD";
  return new Request(new URL(message.url ?? "/", "http://mock"), {
    method,
    headers,
    ...(hasBody ? { body: Readable.toWeb(message) as ReadableStream, duplex: "half" } : {}),
  });
}

async function send(response: Response, target: ServerResponse): Promise<void> {
  target.writeHead(response.status, Object.fromEntries(response.headers));
  if (!response.body) {
    target.end();
    return;
  }
  const body = Readable.fromWeb(response.body as NodeReadableStream);
  target.on("close", () => body.destroy());
  for await (const chunk of body) target.write(chunk);
  target.end();
}

/** Answers `/api` from memory, so the interface can be worked on without Python. */
export function mockBackend(): Plugin {
  return {
    name: "recitara-mock-backend",
    async configureServer(vite) {
      // Loaded through Vite, so that this file is all the configuration has to know.
      const { MockServer } = (await vite.ssrLoadModule("/mock/server.ts")) as typeof Mock;
      const server = new MockServer("shelf", Number(process.env.MOCK_STEP_MS ?? 900));
      vite.watcher.on("change", (file) => {
        if (file.startsWith(`${vite.config.root}/mock/`)) void vite.restart();
      });
      vite.middlewares.use((message, response, next) => {
        if (!message.url?.startsWith("/api")) {
          next();
          return;
        }
        server
          .handle(toRequest(message))
          .then((answer) => send(answer, response))
          .catch(() => response.end());
      });
    },
  };
}
