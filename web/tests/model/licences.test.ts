import { describe, expect, it } from "vitest";

import { packagesOf } from "../../tools/licences";

const modules = (...paths: string[]) => paths.map((path) => `${process.cwd()}/${path}`);

describe("the licences that are passed on", () => {
  it("are complete, for fonts as for code, and leave our own files out", () => {
    const packages = packagesOf(
      modules(
        "node_modules/@fontsource-variable/besley/wght.css",
        "node_modules/react/cjs/react.production.js?commonjs",
        "node_modules/react/index.js",
        "src/App.tsx",
      ),
    );
    expect(packages.map((p) => p.name)).toEqual(["@fontsource-variable/besley", "react"]);
    expect(packages[0]?.text).toMatch(/SIL OPEN FONT LICENSE/i);
    expect(packages[1]?.text).toMatch(/Permission is hereby granted/);
  });
});
