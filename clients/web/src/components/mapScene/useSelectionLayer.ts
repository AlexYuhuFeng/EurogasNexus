import { useEffect, useRef, type RefObject } from "react";
import type { Map as MapLibreMap } from "maplibre-gl";
import type { EdgeDTO, FacilityDTO, MapSituationDTO, NodeDTO } from "@/api/client";
import type { RenderableNetworkLine } from "@/app/networkMapLines";
import { SITUATION_COLOURS } from "@/app/mapSituation";
import {
  hubAdjacencyEdges,
  isDrawnAdjacency,
  isZoneMembershipEdge,
  presentationPath,
  zoneMemberIds,
} from "@/app/mapLineGeometry";
import { labelFont, type MapTileProviderId } from "@/app/mapTileProviders";
import { cargoEta, cargoMapLabel } from "@/app/mapCargo";
import { sitePipelines, siteSituation, type MapSelection, type Site } from "@/app/mapSelection";
import { upsertSource } from "./mapGeoJsonSource";

interface SelectionLayerOptions {
  mapRef: RefObject<MapLibreMap | null>;
  mapReady: boolean;
  effectiveTheme: "light" | "dark";
  mapTileProviderId: MapTileProviderId;
  view: "network" | "book";
  viewEmphasis: Record<"network" | "book", Record<string, unknown>>;
  selection: MapSelection | null;
  replayActive: boolean;
  situation: MapSituationDTO | null;
  sites: Site[];
  nodes: NodeDTO[];
  edges: EdgeDTO[];
  facilities: FacilityDTO[];
  nodeLookup: Map<string, NodeDTO>;
  verifiedPipelineLines: RenderableNetworkLine[];
  bookEmphasis?: { ours: ReadonlySet<string>; reachable: ReadonlySet<string> } | null;
  toMapCoordinates: (lon: number, lat: number) => [number, number];
  t: (key: string, options?: Record<string, unknown>) => string;
}

/**
 * Selection overlay: draws the selected cargo, site, or hub and what it relates to on top of the
 * map while dimming unrelated layers.
 */
export function useSelectionLayer({
  mapRef,
  mapReady,
  effectiveTheme,
  mapTileProviderId,
  view,
  viewEmphasis,
  selection,
  replayActive,
  situation,
  sites,
  nodes,
  edges,
  facilities,
  nodeLookup,
  verifiedPipelineLines,
  bookEmphasis,
  toMapCoordinates,
  t,
}: SelectionLayerOptions) {
  const dimmedRef = useRef<Map<string, unknown>>(new Map());
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const accent = SITUATION_COLOURS[effectiveTheme].own;
    type Coord = [number, number];
    const lines: Array<{ part: string; coords: Coord[] }> = [];
    const points: Array<{ part: string; at: Coord }> = [];
    const labels: Array<{ at: Coord; text: string }> = [];
    let hubMembers: Set<string> | null = null;
    if (selection?.kind === "cargo" && situation) {
      const cargo = situation.cargoes.find((item) => item.cargo_id === selection.id);
      if (cargo) {
        // The vessel where it was reported, the track it sailed (only from its position history)
        // and the direction to its terminal, with the terminal named; the card is in the panel.
        const at = cargo.position ?? (cargo.status === "loading" ? cargo.origin : null);
        if (cargo.track.length > 1) {
          lines.push({ part: "sailed", coords: cargo.track.map(([lon, lat]) => [lon, lat] as Coord) });
        }
        if (at && cargo.destination && cargo.status === "laden") {
          lines.push({ part: "ahead", coords: [[at.lon, at.lat], [cargo.destination.lon, cargo.destination.lat]] });
        }
        if (cargo.destination) {
          points.push({ part: "end", at: [cargo.destination.lon, cargo.destination.lat] });
          if (cargo.destination_terminal) {
            labels.push({ at: [cargo.destination.lon, cargo.destination.lat], text: cargo.destination_terminal });
          }
        }
        if (at) points.push({ part: "current", at: [at.lon, at.lat] });
      }
    } else if (selection?.kind === "site") {
      const site = sites.find((item) => item.id === selection.id);
      if (site) {
        const ids = new Set(site.members.map((member) => member.id));
        for (const node of nodes) if (ids.has(node.id)) points.push({ part: "current", at: [node.lon, node.lat] });
        for (const facility of facilities) {
          if (ids.has(facility.id)) points.push({ part: "current", at: [facility.lon, facility.lat] });
        }
        for (const line of verifiedPipelineLines) {
          if (ids.has(line.from.id) || ids.has(line.to.id)) {
            lines.push({ part: "link", coords: line.geometryCoordinates as Coord[] });
          }
        }
        // A point inside a market area (storage, LNG, production) shows its one link to the
        // hub of the zone it delivers into: membership, drawn only on selection.
        for (const edge of edges) {
          if (!ids.has(edge.from_node_id) && !ids.has(edge.to_node_id)) continue;
          const from = nodeLookup.get(edge.from_node_id);
          const to = nodeLookup.get(edge.to_node_id);
          if (!from || !to || !isZoneMembershipEdge(edge, from, to)) continue;
          if (![from.lon, from.lat, to.lon, to.lat].every(Number.isFinite)) continue;
          lines.push({ part: "ahead", coords: [[from.lon, from.lat], [to.lon, to.lat]] });
        }
        if (situation) {
          for (const cargo of siteSituation(site, situation).inbound) {
            const at = cargo.position ?? cargo.origin;
            if (at) {
              lines.push({ part: "ahead", coords: [[at.lon, at.lat], [site.lon, site.lat]] });
              points.push({ part: "end", at: [at.lon, at.lat] });
              labels.push({ at: [at.lon, at.lat], text: cargoMapLabel(cargo, cargoEta(cargo, Date.now()), t) });
            }
          }
        }
        if (!sitePipelines(site, edges).length && !points.length) {
          points.push({ part: "current", at: [site.lon, site.lat] });
        }
      }
    } else if (selection?.kind === "hub") {
      const hub = nodes.find((node) => node.node_type === "hub" && node.name.toUpperCase() === selection.id);
      if (hub) {
        points.push({ part: "current", at: [hub.lon, hub.lat] });
        // A hub is a market area: its points are marked, never wired to the hub.
        hubMembers = zoneMemberIds(hub.id, edges);
        // Its connections to neighbouring market areas are emphasised (one line per pair, as
        // drawn by default, and the pipelines leaving from them); every other interconnection
        // point joining it to a neighbour is ringed, not wired, so selection never fans out.
        for (const edge of hubAdjacencyEdges(hub.id, edges)) {
          hubMembers.add(edge.from_node_id === hub.id ? edge.to_node_id : edge.from_node_id);
          if (!isDrawnAdjacency(edge)) continue;
          const from = nodeLookup.get(edge.from_node_id);
          const to = nodeLookup.get(edge.to_node_id);
          if (!from || !to || ![from.lon, from.lat, to.lon, to.lat].every(Number.isFinite)) continue;
          lines.push({ part: "link", coords: presentationPath(edge) ?? [[from.lon, from.lat], [to.lon, to.lat]] });
        }
        for (const node of nodes) {
          if (hubMembers.has(node.id) && Number.isFinite(node.lon) && Number.isFinite(node.lat)) {
            points.push({ part: "member", at: [node.lon, node.lat] });
          }
        }
      }
    }
    const lineData = {
      type: "FeatureCollection" as const,
      features: lines.map((line) => ({
        type: "Feature" as const,
        properties: { part: line.part },
        geometry: {
          type: "LineString" as const,
          coordinates: line.coords.map(([lon, lat]) => toMapCoordinates(lon, lat)),
        },
      })),
    };
    const pointData = {
      type: "FeatureCollection" as const,
      features: points.map((item) => ({
        type: "Feature" as const,
        properties: { part: item.part },
        geometry: { type: "Point" as const, coordinates: toMapCoordinates(item.at[0], item.at[1]) },
      })),
    };
    if (upsertSource(map, "selection-lines", lineData)) {
      map.addLayer({
        id: "selection-lines",
        type: "line",
        source: "selection-lines",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": accent, "line-width": 3.4, "line-opacity": 0.95 },
      });
      map.addLayer({
        id: "selection-lines-ahead",
        type: "line",
        source: "selection-lines",
        filter: ["==", ["get", "part"], "ahead"],
        layout: { "line-cap": "round" },
        paint: { "line-color": accent, "line-width": 2.6, "line-dasharray": [1.5, 1.8] },
      });
      map.setFilter("selection-lines", ["!=", ["get", "part"], "ahead"]);
    }
    if (upsertSource(map, "selection-points", pointData)) {
      map.addLayer({
        id: "selection-points",
        type: "circle",
        source: "selection-points",
        paint: {
          "circle-radius": ["match", ["get", "part"], "current", 11, "member", 5, 7],
          "circle-color": "rgba(0,0,0,0)",
          "circle-stroke-color": accent,
          "circle-stroke-width": ["match", ["get", "part"], "current", 3, "member", 1.5, 2],
        },
      });
    }
    map.setPaintProperty("selection-lines", "line-color", accent);
    map.setPaintProperty("selection-lines-ahead", "line-color", accent);
    map.setPaintProperty("selection-points", "circle-stroke-color", accent);
    // Everything else steps back while something is selected.
    const dimmable: Array<[string, string]> = [
      ["nodes-circle", "circle-opacity"],
      ["node-clusters", "circle-opacity"],
      ["verified-pipeline-lines", "line-opacity"],
      ["network-link-lines", "line-opacity"],
      ["adjacency-points", "circle-opacity"],
      ["indicative-route-lines", "line-opacity"],
      ["book-flow-lines", "line-opacity"],
      ["situation-facilities", "icon-opacity"],
      ["situation-flows", "circle-opacity"],
      ["situation-pipeline-flow", "line-opacity"],
      ["situation-cargo-sailed", "line-opacity"],
      ["situation-cargo-ahead", "line-opacity"],
      ["situation-regas", "circle-opacity"],
      ["situation-contracts", "circle-opacity"],
      ["situation-cargo-positions", "icon-opacity"],
      ["situation-outages", "circle-opacity"],
    ];
    const emphasis: Record<string, unknown> = { ...viewEmphasis[view] };
    if (view === "book" && bookEmphasis && (bookEmphasis.ours.size || bookEmphasis.reachable.size)) {
      // Our book: what relates to the deals stands out, everything else dims.
      const ours = ["literal", [...bookEmphasis.ours]];
      const related = ["literal", [...bookEmphasis.ours, ...bookEmphasis.reachable]];
      emphasis["nodes-circle"] = [
        "case",
        ["in", ["get", "id"], ours],
        1,
        ["in", ["get", "id"], ["literal", [...bookEmphasis.reachable]]],
        0.7,
        0.12,
      ];
      emphasis["network-link-lines"] = [
        "case",
        ["all", ["in", ["get", "from_node_id"], related], ["in", ["get", "to_node_id"], related]],
        0.6,
        0.12,
      ];
      emphasis["adjacency-points"] = ["case", ["in", ["get", "id"], related], 0.9, 0.15];
    }
    for (const [layerId, property] of dimmable) {
      if (!map.getLayer(layerId)) continue;
      const key = `${layerId}|${property}`;
      // The layer's own opacity, read once before this effect ever changes it.
      if (!dimmedRef.current.has(key)) dimmedRef.current.set(key, map.getPaintProperty(layerId, property as never) ?? 1);
      const base = emphasis[layerId] ?? dimmedRef.current.get(key);
      // A selected hub keeps its zone's points at full strength and steps the rest back.
      const dimmed =
        hubMembers && layerId === "nodes-circle"
          ? ["case", ["in", ["get", "id"], ["literal", [...hubMembers]]], 0.95, 0.2]
          : 0.25;
      map.setPaintProperty(layerId, property as never, (selection || replayActive ? dimmed : base) as never);
    }
    // The selection's names: a symbol layer above the map's own labels, so they win a collision.
    const selectionLabelData = {
      type: "FeatureCollection" as const,
      features: labels.map((label) => ({
        type: "Feature" as const,
        properties: { text: label.text },
        geometry: { type: "Point" as const, coordinates: toMapCoordinates(label.at[0], label.at[1]) },
      })),
    };
    if (upsertSource(map, "selection-labels", selectionLabelData)) {
      map.addLayer({
        id: "selection-labels",
        type: "symbol",
        source: "selection-labels",
        layout: {
          "text-field": ["get", "text"],
          "text-font": labelFont(mapTileProviderId, "bold"),
          "text-size": 12,
          "text-variable-anchor": ["left", "right", "top", "bottom"],
          "text-radial-offset": 1.1,
          "text-justify": "auto",
          "text-padding": 3,
        },
        paint: {
          "text-color": accent,
          "text-halo-color": SITUATION_COLOURS[effectiveTheme].halo,
          "text-halo-width": 1.4,
        },
      });
    }
    map.setPaintProperty("selection-labels", "text-color", accent);
    map.setPaintProperty("selection-labels", "text-halo-color", SITUATION_COLOURS[effectiveTheme].halo);
    map.moveLayer("selection-labels");
    if (map.getLayer("overlay-blockers")) map.moveLayer("overlay-blockers");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bookEmphasis, edges, effectiveTheme, facilities, mapReady, nodeLookup, nodes, selection, situation, sites, verifiedPipelineLines, view, replayActive]);
}
