import { useEffect, type RefObject } from "react";
import type { Map as MapLibreMap } from "maplibre-gl";
import { prefersReducedMotion } from "@/app/mapMotion";
import { SITUATION_COLOURS } from "@/app/mapSituation";
import { upsertSource } from "./mapGeoJsonSource";

export interface MapReplayState {
  path: Array<[number, number]>;
  sailed: Array<[number, number]>;
  at: [number, number];
  label: string;
}

interface ReplayLayerOptions {
  mapRef: RefObject<MapLibreMap | null>;
  mapReady: boolean;
  effectiveTheme: "light" | "dark";
  replay: MapReplayState | null;
  toMapCoordinates: (lon: number, lat: number) => [number, number];
}

/**
 * Installs and updates completed-voyage replay layers (faint full path, accented sailed leg,
 * vessel marker) and auto-frames the voyage once when replay starts.
 */
export function useReplayLayer({
  mapRef,
  mapReady,
  effectiveTheme,
  replay,
  toMapCoordinates,
}: ReplayLayerOptions) {
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const accent = SITUATION_COLOURS[effectiveTheme].own;
    const project = (coords: Array<[number, number]>) => coords.map(([lon, lat]) => toMapCoordinates(lon, lat));
    const lines = {
      type: "FeatureCollection" as const,
      features: replay
        ? [
            { type: "Feature" as const, properties: { part: "path" }, geometry: { type: "LineString" as const, coordinates: project(replay.path) } },
            ...(replay.sailed.length > 1
              ? [{ type: "Feature" as const, properties: { part: "sailed" }, geometry: { type: "LineString" as const, coordinates: project(replay.sailed) } }]
              : []),
          ]
        : [],
    };
    const vessel = {
      type: "FeatureCollection" as const,
      features: replay
        ? [{ type: "Feature" as const, properties: { label: replay.label }, geometry: { type: "Point" as const, coordinates: toMapCoordinates(replay.at[0], replay.at[1]) } }]
        : [],
    };
    if (upsertSource(map, "replay-lines", lines)) {
      map.addLayer({
        id: "replay-lines",
        type: "line",
        source: "replay-lines",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": accent,
          "line-width": ["case", ["==", ["get", "part"], "sailed"], 3.2, 1.4],
          "line-opacity": ["case", ["==", ["get", "part"], "sailed"], 0.95, 0.3],
        },
      });
    }
    if (upsertSource(map, "replay-vessel", vessel)) {
      map.addLayer({
        id: "replay-vessel",
        type: "circle",
        source: "replay-vessel",
        paint: { "circle-radius": 7, "circle-color": accent, "circle-stroke-color": SITUATION_COLOURS[effectiveTheme].halo, "circle-stroke-width": 2 },
      });
    }
    map.setPaintProperty("replay-lines", "line-color", accent);
    map.setPaintProperty("replay-vessel", "circle-color", accent);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveTheme, mapReady, replay]);

  const replayPathKey = replay ? `${replay.label}|${replay.path.length}` : "";
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !replay) return;
    const points = replay.path.map(([lon, lat]) => toMapCoordinates(lon, lat));
    const lons = points.map(([lon]) => lon);
    const lats = points.map(([, lat]) => lat);
    map.fitBounds(
      [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]],
      { padding: { top: 140, bottom: 110, left: 340, right: 80 }, maxZoom: 6, duration: prefersReducedMotion() ? 0 : 900 },
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapReady, replayPathKey]);
}
