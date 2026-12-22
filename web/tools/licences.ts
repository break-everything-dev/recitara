/** Puts the licence texts of everything that ends up in the built app into `licences.txt`. */

import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";

import type { Plugin } from "vite";

interface Package {
  name: string;
  version: string;
  licence: string;
  text: string;
}

interface Manifest {
  name?: string;
  version?: string;
  license?: string;
}

/** Given to the public without conditions, so packages often come without the text. */
const UNCONDITIONAL = new Map([
  ["Unlicense", "Released into the public domain by its authors. See https://unlicense.org"],
]);

/** The folder of the package a module belongs to, or `null` for our own code. */
function packageFolder(module: string): string | null {
  const path = module.replace(/^\0/, "").replace(/\?.*$/, "");
  if (!path.includes("/node_modules/")) return null;
  for (let folder = dirname(path); !folder.endsWith("/node_modules"); folder = dirname(folder)) {
    const manifest = join(folder, "package.json");
    // Some packages keep nameless manifests in folders inside of them.
    if (existsSync(manifest) && readManifest(folder).name) return folder;
  }
  return null;
}

const readManifest = (folder: string): Manifest =>
  JSON.parse(readFileSync(join(folder, "package.json"), "utf8")) as Manifest;

/**
 * Describes the packages behind a list of modules.
 *
 * Fails if one comes without a licence text: passing it on would then not be allowed, and
 * nobody would notice.
 */
export function packagesOf(modules: Iterable<string>): Package[] {
  const folders = new Set(Array.from(modules, packageFolder).filter((folder) => folder !== null));
  const packages = Array.from(folders, (folder): Package => {
    const { name = folder, version = "", license = "" } = readManifest(folder);
    const file = readdirSync(folder).find((entry) => /^licen[cs]e(?:\.\w+)?$/i.test(entry));
    const text = file ? readFileSync(join(folder, file), "utf8") : UNCONDITIONAL.get(license);
    if (!text) throw new Error(`${name} has no licence text to pass on.`);
    return { name, version, licence: license, text };
  });
  return packages.toSorted((a, b) => a.name.localeCompare(b.name));
}

const RULE = "=".repeat(78);

const asPage = (packages: readonly Package[]): string =>
  [
    "Recitara's web app contains the software and fonts listed here, each under its own licence.",
    packages.map(({ name, version, licence }) => `  ${name} ${version}, ${licence}`).join("\n"),
    ...packages.map(({ name, version, text }) => `${RULE}\n${name} ${version}\n\n${text.trim()}`),
  ].join("\n\n") + "\n";

export function licences(): Plugin {
  return {
    name: "recitara-licences",
    apply: "build",
    generateBundle() {
      const source = asPage(packagesOf(this.getModuleIds()));
      this.emitFile({ type: "asset", fileName: "licences.txt", source });
    },
  };
}
