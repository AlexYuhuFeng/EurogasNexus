import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const STYLES_DIR = path.resolve(fileURLToPath(new URL("../../src/styles", import.meta.url)));

/**
 * Read `src/styles/app.css` and inline its local `@import url("./app/...")` partials in exact
 * declaration order so static CSS invariant tests evaluate the same concatenated stylesheet that
 * Vite bundles for the browser.
 */
export function readAppCss(): string {
  const entry = readFileSync(path.join(STYLES_DIR, "app.css"), "utf8");
  return entry.replace(
    /^@import\s+url\(["'](\.\/app\/[^"']+)["']\)(?:\s+layer\(([^)]+)\))?;$/gm,
    (_match, relPath: string, layerName?: string) => {
      const content = readFileSync(path.resolve(STYLES_DIR, relPath), "utf8");
      return layerName ? `@layer ${layerName} {\n${content}\n}` : content;
    },
  );
}
