/**
 * The live map's colours, by design-token role.
 *
 * MapLibre paints with literal colours and cannot read a CSS variable, so the token values the
 * map uses are repeated here under their token names, and every colour the map draws is looked
 * up from this table by role. tests/mapPalette.test.ts parses src/styles/tokens.css and fails if
 * any value here differs from the token, so the canvas, its legend swatches (which use the same
 * tokens in CSS) and the fallback network drawing always agree.
 */

export type MapTheme = "light" | "dark";

/** Token values, [light, dark], exactly as tokens.css writes them. */
export const MAP_TOKENS = {
  "--ds-surface": ["#ffffff", "#111317"],
  "--ds-border-strong": ["#d4d4d8", "#373b41"],
  "--ds-text-1": ["#18181b", "#f4f4f5"],
  "--ds-text-2": ["#52525b", "#a5a9b1"],
  "--ds-text-3": ["#5f5f68", "#91959c"],
  "--ds-text-disabled": ["#a1a1aa", "#5a5d63"],
  "--ds-accent": ["#1d4ed8", "#6ea8fe"],
  "--ds-positive": ["#166534", "#4ade80"],
  "--ds-status-breach": ["#b91c1c", "#f87171"],
  "--ds-series-2": ["#0f766e", "#2dd4bf"],
  "--ds-series-3": ["#b45309", "#fbbf24"],
  "--ds-series-5": ["#7c3aed", "#a78bfa"],
  "--ds-series-6": ["#4d7c0f", "#a3e635"],
  "--ds-map-pipeline": ["#4b5563", "#9ca3af"],
  "--ds-map-route": ["#111827", "#f8fafc"],
  "--ds-map-hub": ["#0f766e", "#2dd4bf"],
  "--ds-map-lng": ["#7c3aed", "#a78bfa"],
  "--ds-map-interconnector": ["#f97316", "#fb923c"],
  "--ds-map-water": ["#e3ebf3", "#0b1220"],
  "--ds-map-land": ["#ffffff", "#18181b"],
  "--ds-map-node": ["#64748b", "#94a3b8"],
  "--ds-map-context": ["#a1a1aa", "#71717a"],
  "--ds-map-power": ["#be123c", "#fb7185"],
  "--ds-map-intensity-1": ["#ccfbf1", "#134e4a"],
  "--ds-map-intensity-2": ["#5eead4", "#0f766e"],
  "--ds-map-intensity-3": ["#0d9488", "#14b8a6"],
  "--ds-map-intensity-4": ["#134e4a", "#99f6e4"],
} as const satisfies Record<string, readonly [string, string]>;

export type MapToken = keyof typeof MAP_TOKENS;

/** One token's value in a theme. */
export function mapToken(name: MapToken, theme: MapTheme): string {
  return MAP_TOKENS[name][theme === "dark" ? 1 : 0];
}

function roles<R extends Record<string, MapToken>>(spec: R, theme: MapTheme): { [K in keyof R]: string } {
  return Object.fromEntries(Object.entries(spec).map(([role, token]) => [role, mapToken(token, theme)])) as {
    [K in keyof R]: string;
  };
}

/** The network layer: sea, lines and points, matching the layer chips and the legend swatches. */
export function networkColours(theme: MapTheme) {
  return roles(
    {
      background: "--ds-map-water",
      edge: "--ds-map-pipeline",
      link: "--ds-map-pipeline",
      route: "--ds-map-route",
      node: "--ds-map-node",
      zone: "--ds-map-context",
      hub: "--ds-map-hub",
      lng: "--ds-map-lng",
      interconnection: "--ds-map-interconnector",
      stroke: "--ds-surface",
    },
    theme,
  );
}

/** The situation overlay: outages, the book, flows, facilities and opportunities. */
export function situationColours(theme: MapTheme) {
  return roles(
    {
      outageActive: "--ds-status-breach",
      outageScheduled: "--ds-series-3",
      own: "--ds-accent",
      market: "--ds-text-3",
      flow: "--ds-series-2",
      facility: "--ds-text-2",
      opportunity: "--ds-positive",
      halo: "--ds-surface",
    },
    theme,
  );
}

/** Infrastructure icon families (mapIcons.ts). */
export function iconFamilyColours(theme: MapTheme) {
  return roles(
    {
      production: "--ds-series-3",
      lng: "--ds-series-5",
      storage: "--ds-series-2",
      network: "--ds-text-2",
      power: "--ds-map-power",
      halo: "--ds-surface",
    },
    theme,
  );
}

/** The scene's own marks (mapScene.ts): LNG terminals, storage, no published capacity. */
export function sceneColours(theme: MapTheme) {
  return roles({ lng: "--ds-series-5", storage: "--ds-series-6", noCapacity: "--ds-text-disabled" }, theme);
}

/** The bundled outline basemap: land a lifted surface with a hairline coast. */
export function outlineColours(theme: MapTheme) {
  return roles({ land: "--ds-map-land", coast: "--ds-border-strong" }, theme);
}

/** Label ink on the map. */
export function labelColours(theme: MapTheme) {
  return roles({ strong: "--ds-text-1", muted: "--ds-text-2", quiet: "--ds-text-3", context: "--ds-map-context" }, theme);
}

/** The intensity overlay: flows into and out of a zone, outages, and the quiet-to-busy ramp. */
export function intensityColours(theme: MapTheme) {
  return {
    ...roles({ into: "--ds-accent", out: "--ds-series-3", outage: "--ds-status-breach" }, theme),
    ramp: (["--ds-map-intensity-1", "--ds-map-intensity-2", "--ds-map-intensity-3", "--ds-map-intensity-4"] as const).map(
      (token) => mapToken(token, theme),
    ),
  };
}
