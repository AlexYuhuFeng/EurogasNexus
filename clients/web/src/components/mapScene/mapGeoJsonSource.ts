import type { GeoJSONSource, Map as MapLibreMap } from "maplibre-gl";

export type FeatureCollectionData = Parameters<GeoJSONSource["setData"]>[0];

/** What each source last drew, so an update that changes nothing sends nothing to the map. */
const drawnSources = new WeakMap<MapLibreMap, Map<string, string>>();

/**
 * Add a source, or update it in place: a diff applied to the existing source (no layer
 * teardown, so selection, camera and open cards stay). A source whose data did not change is
 * not touched: a revalidation that found nothing new redraws nothing.
 */
export function upsertSource(map: MapLibreMap, id: string, data: FeatureCollectionData): boolean {
  const drawn = drawnSources.get(map) ?? new Map<string, string>();
  drawnSources.set(map, drawn);
  const text = typeof data === "string" ? data : JSON.stringify(data);
  const source = map.getSource(id) as GeoJSONSource | undefined;
  if (source) {
    if (drawn.get(id) !== text) source.setData(data);
    drawn.set(id, text);
    return false;
  }
  map.addSource(id, { type: "geojson", data });
  drawn.set(id, text);
  return true;
}
