/**
 * The token foundation (UX-01): one token file, src/styles/tokens.css, defines the scales; the
 * legacy variable families are gone now that every stylesheet uses the roles, and the shell's
 * ownership points use the tokens directly.
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import test from "node:test";
import { readAppCss } from "./support/readAppCss.ts";

const css = readAppCss();
const tokens = readFileSync(new URL("../src/styles/tokens.css", import.meta.url), "utf8");

function selectorBlocks(selector: string): string[] {
  return [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .filter(([, header]) => header.split(",").some((item) => item.trim() === selector))
    .map(([, , body]) => body);
}

function activeDeclaration(selector: string, property: string): string {
  const propertyPattern = new RegExp(`(?:^|;)\\s*${property}:\\s*([^;]+);`, "g");
  const values = selectorBlocks(selector).flatMap((body) =>
    [...body.matchAll(propertyPattern)].map(([, value]) => value.trim()),
  );
  assert.ok(values.length > 0, `missing ${property} for ${selector}`);
  return values.at(-1) as string;
}

/** A token's value in the light theme of tokens.css, following var() references. */
function resolveToken(value: string, depth = 0): string {
  const token = value.match(/^var\((--[^)]+)\)$/)?.[1];
  if (!token || depth > 8) return value;
  const declaration = new RegExp(`\\n\\s*${token}:\\s*([^;]+);`).exec(tokens);
  assert.ok(declaration, `missing token declaration for ${token}`);
  return resolveToken(declaration[1].trim(), depth + 1);
}

test("the token file defines the approved scales", () => {
  const scale = {
    "--ds-text-xs": "12px",
    "--ds-text-sm": "12px",
    "--ds-text-base": "13px",
    "--ds-text-md": "15px",
    "--ds-text-xl": "18px",
    "--ds-text-num": "20px",
    "--ds-space-05": "2px",
    "--ds-space-1": "4px",
    "--ds-space-2": "8px",
    "--ds-space-3": "12px",
    "--ds-space-4": "16px",
    "--ds-space-6": "24px",
    "--ds-space-8": "32px",
    "--ds-control-sm": "28px",
    "--ds-control": "32px",
    "--ds-control-touch": "44px",
    "--ds-radius-sm": "4px",
    "--ds-radius-md": "8px",
    "--ds-radius-pill": "999px",
    "--ds-duration-fast": "80ms",
    "--ds-duration-base": "160ms",
    "--ds-duration-slow": "240ms",
    "--ds-duration-map": "400ms",
  };
  for (const [name, value] of Object.entries(scale)) {
    assert.equal(resolveToken(`var(${name})`), value, name);
  }
  // Weights 400, 500, 600 only.
  assert.deepEqual(
    ["regular", "medium", "semibold"].map((w) => resolveToken(`var(--ds-weight-${w})`)),
    ["400", "500", "600"],
  );
});

test("the legacy variable families are no longer declared", () => {
  // Every stylesheet uses the ds-* roles (the token lint's baseline is empty), so the older
  // names are not kept as aliases; the lint fails on any stylesheet that uses one.
  const declared = [...tokens.matchAll(/^\s*(--[a-z0-9-]+)\s*:/gm)].map(([, name]) => name);
  const legacy = declared.filter(
    (name) =>
      /^--(eg|space|text|radius|control|motion)-/.test(name) ||
      ["--bg", "--surface", "--surface-strong", "--text", "--muted", "--border", "--accent", "--warning", "--danger", "--shadow"].includes(name) ||
      ["--ds-text-lg", "--ds-text-2xl", "--ds-text-3xl", "--ds-space-5", "--ds-radius-lg", "--ds-control-lg", "--ds-duration", "--ds-shadow-sm", "--ds-shadow-md", "--ds-shadow-lg", "--ds-positive-soft", "--ds-negative-soft", "--ds-warning", "--ds-warning-soft"].includes(name),
  );
  assert.deepEqual(legacy, []);
});

test("shared shell surfaces use the tokens at their ownership points", () => {
  assert.match(
    css,
    /\.cockpit-app \.cockpit-topbar \{[\s\S]*?gap: var\(--ds-space-2\) var\(--ds-space-3\);[\s\S]*?padding: var\(--ds-space-3\) var\(--ds-space-4\);/,
  );
  assert.match(css, /\.workspace-pill,[\s\S]*?\.topbar-search \{[\s\S]*?min-height: var\(--ds-control\);/);
  assert.match(css, /\.cockpit-app \.workspace-primary-tabs \{[\s\S]*?border-radius: var\(--ds-radius-sm\);/);
  assert.match(css, /\.workspace-menu \{[\s\S]*?border-radius: var\(--ds-radius-md\);/);
  // The endpoint banner is gone (shell status indicator + DataProblemNotice, design-system.css).
  assert.doesNotMatch(css, /\.endpoint-error-banner/);
});

test("scoped shell declarations resolve to canonical active values", () => {
  assert.equal(resolveToken(activeDeclaration(".topbar-search", "border-radius")), "4px");
  assert.equal(resolveToken(activeDeclaration(".cockpit-app .header-controls select", "border-radius")), "4px");
  assert.equal(resolveToken(activeDeclaration(".cockpit-app .status-badge", "border-radius")), "4px");
  assert.equal(resolveToken(activeDeclaration(".cockpit-app .workspace-primary-tabs", "border-radius")), "4px");
  assert.equal(activeDeclaration(".cockpit-app .panel", "padding"), "16px");
  assert.equal(activeDeclaration(".section-heading", "gap"), "12px");
});

test("every variable a stylesheet reads is declared somewhere", () => {
  // A var() with no declaration and no fallback draws nothing (the spreads board's net figure
  // once read --ds-pnl-pos, which never existed, so it lost its P&L colour without a sign).
  const srcRoot = new URL("../src/", import.meta.url);
  const files = readdirSync(srcRoot, { recursive: true, encoding: "utf8" }).filter((file) =>
    /\.(css|ts|tsx)$/.test(file),
  );
  const sources = files.map((file) => ({ file, text: readFileSync(new URL(file, srcRoot), "utf8") }));
  const declared = new Set<string>();
  const declaredInCss = new Set<string>();
  for (const { file, text } of sources) {
    for (const [, name] of text.matchAll(/(--[a-zA-Z0-9-]*[a-zA-Z0-9])\s*:/g)) {
      declared.add(name);
      if (file.endsWith(".css")) declaredInCss.add(name);
    }
    // Variables set from script (style={{ "--x": … }}, setProperty("--x", …)).
    for (const [, name] of text.matchAll(/["'`](--[a-zA-Z0-9-]*[a-zA-Z0-9])["'`]/g)) declared.add(name);
  }
  const undeclared: string[] = [];
  for (const { file, text } of sources.filter(({ file }) => file.endsWith(".css"))) {
    for (const [, name, rest] of text.matchAll(/var\(\s*(--[a-zA-Z0-9-]*[a-zA-Z0-9])\s*([,)])/g)) {
      if (rest !== ")") continue;
      // A design token (--ds-*) is declared in a stylesheet, not only named in script: a token's
      // name written in TypeScript (app/mapPalette.ts lists the map's) does not define it.
      const known = name.startsWith("--ds-") ? declaredInCss.has(name) : declared.has(name);
      if (!known) undeclared.push(`${file}: ${name}`);
    }
  }
  assert.deepEqual([...new Set(undeclared)], []);
});
