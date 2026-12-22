import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

import { licences } from "./tools/licences.ts";
import { mockBackend } from "./mock/vitePlugin.ts";

const here = (path: string) => fileURLToPath(new URL(path, import.meta.url));

/** Where `recitara serve` listens while you work on the interface. */
const BACKEND = process.env.RECITARA_BACKEND ?? "http://127.0.0.1:8765";

export default defineConfig(({ mode }) => ({
  plugins: [react(), licences(), ...(mode === "mock" ? [mockBackend()] : [])],
  resolve: { alias: { "@mock": here("./mock"), "@": here("./src") } },
  build: {
    outDir: here("../src/recitara/server/static"),
    // The folder is outside `web/`, so Vite asks us to say that emptying it is intended.
    emptyOutDir: true,
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    ...(mode === "mock" ? {} : { proxy: { "/api": BACKEND, "/openapi.json": BACKEND } }),
  },
  test: {
    environment: "jsdom",
    setupFiles: [here("./tests/setup.ts")],
    include: ["tests/**/*.test.{ts,tsx}"],
    css: false,
    testTimeout: 20_000,
  },
}));
