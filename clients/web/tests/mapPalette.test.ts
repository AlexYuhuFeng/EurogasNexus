/**
 * The live map paints with the design tokens (app/mapPalette.ts repeats their values because
 * MapLibre cannot read a CSS variable). Each repeated value must equal the token in
 * src/styles/tokens.css in both themes, and the map must draw no colour of its own, so the
 * canvas, the layer chips and legend swatches (CSS, same tokens) and the fallback drawing agree.
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  MAP_TOKENS,
  iconFamilyColours,
  intensityColours,
  labelColours,
  networkColours,
  outlineColours,
  sceneColours,
  situationColours,
} from "../src/app/mapPalette.ts";

const css = readFileSync(new URL("../src/styles/tokens.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

function block(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  assert.ok(start >= 0, `${selector} block in tokens.css`);
  const body = css.slice(css.indexOf("{", start) + 1, css.indexOf("\n}", start));
  return Object.fromEntries([...body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
}

const light = block(":root");
const dark = { ...light, ...block(":root.dark") };

function resolve(theme: Record<string, string>, name: string, depth = 0): string {
  const value = theme[name];
  assert.ok(value !== undefined, `token ${name} is defined in tokens.css`);
  const ref = value.match(/^var\((--[\w-]+)\)$/);
  return ref && depth < 8 ? resolve(theme, ref[1], depth + 1) : value.toLowerCase();
}

test("every map colour is the token tokens.css defines, in both themes", () => {
  for (const [name, [lightValue, darkValue]] of Object.entries(MAP_TOKENS)) {
    assert.equal(lightValue, resolve(light, name), `${name} (light)`);
    assert.equal(darkValue, resolve(dark, name), `${name} (dark)`);
  }
});

test("every role the map paints resolves to one of those tokens", () => {
  const known = new Set(Object.values(MAP_TOKENS).flat());
  for (const theme of ["light", "dark"] as const) {
    const all = [
      networkColours(theme),
      situationColours(theme),
      iconFamilyColours(theme),
      sceneColours(theme),
      outlineColours(theme),
      labelColours(theme),
    ].flatMap((roles) => Object.values(roles));
    const intensity = intensityColours(theme);
    for (const colour of [...all, intensity.into, intensity.out, intensity.outage, ...intensity.ramp]) {
      assert.ok(known.has(colour), `${theme}: ${colour} is a token value`);
    }
  }
});

test("the canvas and its legend use the same tokens for each layer", () => {
  const read = (file: string) => readFileSync(new URL(`../src/${file}`, import.meta.url), "utf8");
  const calm = read("components/map-calm.css");
  const swatch = (layer: string) => calm.match(new RegExp(`\\.map-layer-swatch\\.layer-${layer} \\{[^}]*background: var\\((--[\\w-]+)\\)`))?.[1];
  assert.equal(swatch("network"), "--ds-map-node");
  assert.equal(swatch("lng"), "--ds-map-lng");
  assert.equal(swatch("ips"), "--ds-map-interconnector");
  assert.equal(swatch("hubs"), "--ds-map-hub");
  assert.equal(swatch("flows"), "--ds-series-2");
  assert.equal(swatch("outages"), "--ds-status-breach");
  // The key's point swatches: the last rule that sets each one, in any stylesheet.
  const sheets = [read("styles/app/network-cockpit.css"), read("styles/design-system.css")].join("\n");
  const last = (selector: string) => {
    const rules = [...sheets.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter(([, head]) =>
      head.replace(/\/\*[\s\S]*?\*\//g, "").split(",").some((item) => item.trim() === selector),
    );
    const values = rules.flatMap(([, , body]) => [...body.matchAll(/background:\s*var\((--[\w-]+)\)/g)].map((m) => m[1]));
    return values.at(-1);
  };
  assert.equal(last(".node-swatch.network"), "--ds-map-node");
  assert.equal(last(".node-swatch.lng"), "--ds-map-lng");
  assert.equal(last(".node-swatch.ips"), "--ds-map-interconnector");
  assert.equal(last(".node-swatch.hubs"), "--ds-map-hub");
  for (const theme of ["light", "dark"] as const) {
    const colours = networkColours(theme);
    const t = theme === "light" ? light : dark;
    assert.equal(colours.node, resolve(t, "--ds-map-node"));
    assert.equal(colours.hub, resolve(t, "--ds-map-hub"));
    assert.equal(colours.lng, resolve(t, "--ds-map-lng"));
    assert.equal(colours.interconnection, resolve(t, "--ds-map-interconnector"));
    assert.equal(colours.route, resolve(t, "--ds-map-route"));
    assert.equal(situationColours(theme).flow, resolve(t, "--ds-series-2"));
    assert.equal(situationColours(theme).outageActive, resolve(t, "--ds-status-breach"));
  }
});

test("no map module writes a colour literal outside the palette", () => {
  const src = fileURLToPath(new URL("../src/", import.meta.url));
  const files = [
    ...["app/mapSituation.ts", "app/mapIcons.ts", "app/mapScene.ts", "app/mapTileProviders.ts", "components/GasNetworkMap.tsx"],
    ...readdirSync(path.join(src, "components/mapScene"))
      .filter((name) => name.endsWith(".ts"))
      .map((name) => `components/mapScene/${name}`),
  ];
  for (const file of files) {
    const full = path.join(src, file);
    if (!statSync(full).isFile()) continue;
    const code = readFileSync(full, "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
    // rgba(0,0,0,0) is a transparent hit area, not a colour anyone sees.
    const literals = [...code.matchAll(/#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|rgba?\([^)]*\)/g)]
      .map((m) => m[0])
      .filter((value) => value.replace(/\s/g, "") !== "rgba(0,0,0,0)");
    assert.deepEqual(literals, [], `${file} paints a colour that is not a token`);
  }
});
