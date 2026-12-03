/**
 * UX R11 (research/16B), revised by the web client design (amendment 6): a Compact/Comfortable
 * choice, compact by default. Compact re-points the row tokens (32 → 28, header 28 → 24, the
 * board's row 28 → 24) and the table numerals (14 → 13 px); Comfortable has 14 px numerals and
 * 28 px board rows. Control heights, the touch height and spacing are the same in both, and
 * nothing falls under 12 px or 24 px.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { applyDensity, DENSITIES, isDensity } from "../src/app/model/density.ts";

const SRC = new URL("../src/", import.meta.url);
const tokens = readFileSync(new URL("styles/tokens.css", SRC), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

function block(selector: string): Record<string, string> {
  const start = tokens.indexOf(`${selector} {`);
  assert.ok(start >= 0, `${selector} block in tokens.css`);
  const body = tokens.slice(tokens.indexOf("{", start) + 1, tokens.indexOf("}", start));
  return Object.fromEntries([...body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
}

test("two densities, compact by default; anything else falls back to compact", () => {
  assert.deepEqual(DENSITIES, ["comfortable", "compact"]);
  assert.equal(isDensity("compact"), true);
  assert.equal(isDensity("cozy"), false);
  const root = { dataset: {} as DOMStringMap };
  assert.equal(applyDensity("comfortable", root), "comfortable");
  assert.equal(root.dataset.density, "comfortable");
  assert.equal(applyDensity("cozy", root), "compact");
  assert.equal(root.dataset.density, "compact");
});

test("compact changes the row heights and the table numerals, nothing else", () => {
  const base = block(":root");
  const compact = block(':root[data-density="compact"]');
  assert.deepEqual(Object.keys(compact).sort(), ["--ds-row", "--ds-row-board", "--ds-row-header", "--ds-text-table"]);
  assert.equal(base["--ds-row"], "32px");
  assert.equal(base["--ds-row-header"], "28px");
  assert.equal(base["--ds-row-board"], "28px");
  assert.equal(base["--ds-text-table"], "14px");
  assert.equal(compact["--ds-row"], "28px");
  assert.equal(compact["--ds-row-header"], "24px");
  // The board row stays 24 px in Compact; table numerals are 13 px.
  assert.equal(compact["--ds-row-board"], "24px");
  assert.equal(compact["--ds-text-table"], "13px");
  // Nothing under 12 px, rows at or above the smallest target size (WCAG 2.5.8, 24 px).
  assert.ok(Number.parseFloat(base["--ds-text-xs"]) >= 12);
  for (const key of ["--ds-row", "--ds-row-board", "--ds-row-header"]) assert.ok(Number.parseFloat(compact[key]) >= 24);
});

test("the choice is offered in Settings and follows the person; the account menu leaves it to Settings", () => {
  const panels = readFileSync(new URL("components/PreferencesPanels.tsx", SRC), "utf8");
  assert.match(panels, /density: \[\s*\{ value: "comfortable", labelKey: "preferences\.density\.comfortable" \},\s*\{ value: "compact", labelKey: "preferences\.density\.compact" \},/);
  assert.match(panels, /const GENERAL_KEYS: ChoiceKey\[\] = \[[^\]]*"density"/);
  const menu = readFileSync(new URL("components/HeaderPreferencesMenu.tsx", SRC), "utf8");
  assert.doesNotMatch(menu, /DENSITIES\.map\(/);
  const remote = readFileSync(new URL("app/preferences/remotePreferences.ts", SRC), "utf8");
  assert.match(remote, /useDensityStore\.getState\(\)\.setDensity\(effective\.density/);
  const main = readFileSync(new URL("main.tsx", SRC), "utf8");
  assert.match(main, /applyStoredDensity\(\);/, "the stored density applies before the first paint");
});

test("every density string exists in English and Chinese", () => {
  for (const language of ["en", "zh"]) {
    const strings = JSON.parse(readFileSync(new URL(`i18n/${language}.json`, SRC), "utf8")) as Record<string, string>;
    for (const key of ["preferences.density", "preferences.density.comfortable", "preferences.density.compact"]) {
      assert.ok(strings[key], `${language}: ${key}`);
    }
  }
});
