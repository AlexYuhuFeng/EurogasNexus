import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

// docs/product/DESIGN_TOKENS.md: one token set, one type scale. These counts may only go down.
const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../src");
const MAX_LEGACY_COLOUR_LITERALS = 300;

function cssFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) return cssFiles(full);
    return name.endsWith(".css") ? [full] : [];
  });
}

// The design system owns the ds-* layers, with the files it imports into them (tokens,
// primitives); every other stylesheet is legacy.
const DESIGN_SYSTEM = readFileSync(path.join(SRC, "styles/design-system.css"), "utf8");
const IMPORTED = [...DESIGN_SYSTEM.matchAll(/@import url\("([^"]+)"\)( layer\(ds-[a-z]+\))?;/g)].map((m) =>
  path.resolve(SRC, "styles", m[1]),
);
const files = cssFiles(SRC).filter((file) => !file.endsWith("design-system.css") && !IMPORTED.includes(file));

const APP_CSS = readFileSync(path.join(SRC, "styles/app.css"), "utf8");
const LEGACY_IMPORTED = new Set(
  [...APP_CSS.matchAll(/@import url\("(\.\/app\/[^"]+)"\) layer\(legacy\);/g)].map((m) =>
    path.resolve(SRC, "styles", m[1]),
  ),
);
const APP_OVERRIDES = path.resolve(SRC, "styles/app/overrides.css");

test("every legacy stylesheet sits in the legacy cascade layer", () => {
  for (const file of files) {
    if (file === path.join(SRC, "styles/app.css")) {
      assert.ok(LEGACY_IMPORTED.size > 0, "app.css must import its legacy partials into layer(legacy)");
      continue;
    }
    if (LEGACY_IMPORTED.has(file) || file === APP_OVERRIDES) continue;
    assert.ok(readFileSync(file, "utf8").trimStart().startsWith("@layer legacy {"), file);
  }
});

test("font sizes come from the type scale, not pixel literals", () => {
  for (const file of files) {
    const literals = readFileSync(file, "utf8").match(/font-size:\s*\d+(\.\d+)?px/g) ?? [];
    assert.deepEqual(literals, [], file);
  }
});

test("hard-coded colours only shrink", () => {
  const count = files
    .map((file) => (readFileSync(file, "utf8").match(/#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)/g) ?? []).length)
    .reduce((a, b) => a + b, 0);
  assert.ok(count <= MAX_LEGACY_COLOUR_LITERALS, `${count} colour literals; use var(--ds-*) tokens`);
});

test("the design system loads first and declares the layer order", () => {
  const main = readFileSync(path.join(SRC, "main.tsx"), "utf8");
  assert.ok(main.indexOf("design-system.css") < main.indexOf("from \"./App\""));
  const ds = readFileSync(path.join(SRC, "styles/design-system.css"), "utf8");
  assert.match(ds, /@layer ds-base, legacy, ds-theme, ds-components, ds-motion;/);
  assert.match(ds, /prefers-reduced-motion: reduce/);
  // Tokens are imported into ds-theme, above legacy, so an old copy of a variable cannot win.
  assert.match(ds, /@import url\("\.\/tokens\.css"\) layer\(ds-theme\);/);
});

test("a disabled button is drawn with the disabled tokens, never a fade of the whole control", () => {
  const ds = readFileSync(path.join(SRC, "styles/design-system.css"), "utf8");
  // A faded primary caught mid-change failed the axe contrast check in CI (on-ink text on a
  // half-transparent ink fill); the disabled look has to be a pair of tokens instead.
  assert.doesNotMatch(ds, /button:disabled\s*\{[^}]*opacity:\s*0?\.\d/);
  assert.match(ds, /button\.primary:disabled,[\s\S]*?\{\s*border-color: var\(--ds-border\);\s*background: var\(--ds-surface-2\);\s*color: var\(--ds-text-disabled\);/);
});

test("production code-split CSS preserves the canonical cascade layer order before ds-base", () => {
  const viteConfig = readFileSync(path.resolve(SRC, "../vite.config.ts"), "utf8");
  assert.match(viteConfig, /@layer ds-base,legacy,ds-theme,ds-components,ds-motion;/);
  assert.match(viteConfig, /preserveCascadeLayerOrder\(\)/);
});
