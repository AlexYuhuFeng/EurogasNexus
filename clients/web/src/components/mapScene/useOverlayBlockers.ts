import { useEffect, type RefObject } from "react";
import type { GeoJSONSource, Map as MapLibreMap } from "maplibre-gl";

interface OverlayBlockersOptions {
  mapRef: RefObject<MapLibreMap | null>;
  mapReady: boolean;
  overlaySelector: string;
}

/**
 * The map's overlays (finder, zoom, control stack, attribution, notices) are HTML over the canvas,
 * which MapLibre's label placement cannot see. Each is mirrored as invisible collision squares in
 * the map's own placement, above every label layer, so a name never sits under an overlay: it
 * moves to a free side or drops out, like any colliding label (owner review 2026-11-26: "nothing
 * overlaps").
 */
export function useOverlayBlockers({ mapRef, mapReady, overlaySelector }: OverlayBlockersOptions) {
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return undefined;
    if (!map.hasImage("overlay-blocker")) {
      map.addImage(
        "overlay-blocker",
        { width: 16, height: 16, data: new Uint8Array(16 * 16 * 4) },
        { pixelRatio: 1 },
      );
    }
    const container = map.getContainer();
    let frame = 0;
    const update = () => {
      frame = 0;
      const box = container.getBoundingClientRect();
      const root = container.closest(".gas-map") ?? container.parentElement;
      const overlays = [...(root?.querySelectorAll(overlaySelector) ?? [])];
      const features: Array<{
        type: "Feature";
        properties: { size: number };
        geometry: { type: "Point"; coordinates: [number, number] };
      }> = [];
      for (const element of overlays) {
        const rect = element.getBoundingClientRect();
        if (rect.width <= 0 || rect.height <= 0) continue;
        const left = Math.max(rect.left, box.left) - box.left;
        const right = Math.min(rect.right, box.right) - box.left;
        const top = Math.max(rect.top, box.top) - box.top;
        const bottom = Math.min(rect.bottom, box.bottom) - box.top;
        if (right <= left || bottom <= top) continue;
        // Squares of the overlay's height (with a small margin) along its width.
        const side = bottom - top + 6;
        for (let x = left + side / 2 - 3; x < right + side / 2 - 3; x += side - 2) {
          const at = map.unproject([Math.min(x, right - 1), (top + bottom) / 2]);
          features.push({
            type: "Feature",
            properties: { size: side / 16 },
            geometry: { type: "Point", coordinates: [at.lng, at.lat] },
          });
        }
      }
      const data = { type: "FeatureCollection" as const, features };
      const source = map.getSource("overlay-blockers") as GeoJSONSource | undefined;
      if (source) source.setData(data);
      else {
        map.addSource("overlay-blockers", { type: "geojson", data });
        map.addLayer({
          id: "overlay-blockers",
          type: "symbol",
          source: "overlay-blockers",
          layout: {
            "icon-image": "overlay-blocker",
            "icon-size": ["get", "size"],
            "icon-allow-overlap": true,
            "icon-ignore-placement": false,
            "icon-pitch-alignment": "viewport",
            "icon-rotation-alignment": "viewport",
          },
        });
      }
      // Placed first: the topmost symbol layer.
      if (map.getLayer("overlay-blockers")) map.moveLayer("overlay-blockers");
    };
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    map.on("move", schedule);
    map.on("resize", schedule);
    // An overlay that opens, closes or changes size (the key, a notice) moves the blockers too.
    const observer = typeof MutationObserver === "function" ? new MutationObserver(schedule) : null;
    const root = container.closest(".gas-map") ?? container.parentElement;
    if (root) observer?.observe(root, { childList: true, subtree: false, attributes: false });
    const resize = typeof ResizeObserver === "function" ? new ResizeObserver(schedule) : null;
    for (const element of root?.querySelectorAll(overlaySelector) ?? []) resize?.observe(element);
    return () => {
      cancelAnimationFrame(frame);
      map.off("move", schedule);
      map.off("resize", schedule);
      observer?.disconnect();
      resize?.disconnect();
    };
  }, [mapReady, mapRef, overlaySelector]);
}
