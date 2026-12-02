import { useEffect, useState, type RefObject } from "react";
import { Popup, type ExpressionSpecification, type GeoJSONSource, type Map as MapLibreMap } from "maplibre-gl";
import type { NodeDTO } from "@/api/client";
import type { RenderableNetworkLine } from "@/app/networkMapLines";
import { labelFont, outlinePalette, type MapTileProvider } from "@/app/mapTileProviders";
import { isZoneOnly } from "@/app/mapLabels";
import {
  CONTEXT_PIPELINES_ATTRIBUTION,
  loadContextPipelines,
  projectContextPipelines,
  type ContextPipelineCollection,
} from "@/app/contextPipelines";
import type { MapSelection } from "@/app/mapSelection";
import { upsertSource } from "./mapGeoJsonSource";

export interface MapColors {
  background: string;
  edge: string;
  link: string;
  route: string;
  node: string;
  zone: string;
  hub: string;
  lng: string;
  interconnection: string;
  stroke: string;
}

export interface HighlightedRouteSegmentFeature {
  type: "Feature";
  properties: Record<string, unknown>;
  geometry: {
    type: "LineString";
    coordinates: Array<[number, number]>;
  };
}

interface NetworkBaseLayersOptions {
  mapRef: RefObject<MapLibreMap | null>;
  mapReady: boolean;
  effectiveTheme: "light" | "dark";
  mapTileProvider: MapTileProvider;
  mapColors: MapColors;
  view: "network" | "book";
  showContextRoutes: boolean;
  filteredNodes: NodeDTO[];
  verifiedPipelineLines: RenderableNetworkLine[];
  indicativeRouteLines: RenderableNetworkLine[];
  matteringLineIds: Set<string>;
  highlightedRouteSegmentFeatures: HighlightedRouteSegmentFeature[];
  toMapCoordinates: (lon: number, lat: number) => [number, number];
  routeLineColor: (colors: { edge: string; route: string }) => ExpressionSpecification;
  linkLineColor: (colors: { link: string; route: string }) => ExpressionSpecification;
  propertyText: (value: unknown, fallback?: string) => string;
  metadataString: (metadata: Record<string, unknown> | null | undefined, key: string, fallback: string) => string;
  focusOn: (map: MapLibreMap, center: [number, number], zoom: number) => void;
  borderCardRef: RefObject<(props: Record<string, unknown>) => string>;
  selectForRef: RefObject<(refId: string, nodeType?: string) => MapSelection | null>;
  setSelection: (next: MapSelection | null) => void;
  onInspectNode?: (nodeId: string, label: string) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

/**
 * Installs and synchronizes the base network topology layers (nodes, clusters, verified pipelines,
 * market-area links, indicative routes, highlighted route segments, and SciGRID_gas context pipes)
 * along with their theme paints and click/hover interactions.
 */
export function useNetworkBaseLayers({
  mapRef,
  mapReady,
  effectiveTheme,
  mapTileProvider,
  mapColors,
  view,
  showContextRoutes,
  filteredNodes,
  verifiedPipelineLines,
  indicativeRouteLines,
  matteringLineIds,
  highlightedRouteSegmentFeatures,
  toMapCoordinates,
  routeLineColor,
  linkLineColor,
  propertyText,
  metadataString,
  focusOn,
  borderCardRef,
  selectForRef,
  setSelection,
  onInspectNode,
  t,
}: NetworkBaseLayersOptions) {
  useEffect(() => {
    const map = mapRef.current;
    // "load" (mapReady) means the style can be edited. isStyleLoaded() is also false while a
    // vector basemap's tiles are still arriving, which skipped this update for good.
    if (!map || !mapReady) return;

    // A vector basemap's own "background" layer is its land colour; leave it to the style.
    if (!mapTileProvider.styleUrl && map.getLayer("background")) {
      map.setPaintProperty("background", "background-color", mapColors.background);
    }
    if (map.getLayer("outline-land")) {
      const palette = outlinePalette(effectiveTheme === "dark" ? "dark" : "light");
      map.setPaintProperty("outline-land", "fill-color", palette.land);
      map.setPaintProperty("outline-coast", "line-color", palette.coast);
    }

    if (map.getLayer("verified-pipeline-lines")) {
      map.setPaintProperty("verified-pipeline-lines", "line-color", routeLineColor(mapColors));
    }
    if (map.getLayer("network-link-lines")) {
      map.setPaintProperty("network-link-lines", "line-color", linkLineColor(mapColors));
    }
    if (map.getLayer("adjacency-points")) {
      map.setPaintProperty("adjacency-points", "circle-color", mapColors.link);
      map.setPaintProperty("adjacency-points", "circle-stroke-color", mapColors.stroke);
    }
    if (map.getLayer("indicative-route-lines")) {
      map.setPaintProperty("indicative-route-lines", "line-color", mapColors.route);
    }
    if (map.getLayer("highlighted-route-verified")) {
      map.setPaintProperty("highlighted-route-verified", "line-color", mapColors.edge);
    }
    if (map.getLayer("highlighted-route-indicative")) {
      map.setPaintProperty("highlighted-route-indicative", "line-color", mapColors.route);
    }
    if (map.getLayer("nodes-circle")) {
      map.setPaintProperty("nodes-circle", "circle-color", [
        "case",
        ["get", "zone_only"],
        mapColors.zone,
        [
          "match",
          ["get", "node_type"],
          "hub",
          mapColors.hub,
          "lng",
          mapColors.lng,
          "interconnection",
          mapColors.interconnection,
          "entry_point",
          mapColors.interconnection,
          mapColors.node,
        ],
      ]);
      map.setPaintProperty("nodes-circle", "circle-stroke-color", mapColors.stroke);
      map.setPaintProperty("nodes-circle", "circle-opacity", [
        "case",
        ["==", ["get", "coordinate_quality"], "display_approximation"],
        0.74,
        0.96,
      ]);
    }
    if (map.getLayer("node-clusters")) {
      map.setPaintProperty("node-clusters", "circle-color", mapColors.node);
      map.setPaintProperty("node-clusters", "circle-stroke-color", mapColors.stroke);
    }
    if (map.getLayer("node-cluster-count")) {
      map.setPaintProperty("node-cluster-count", "text-color", mapColors.stroke);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveTheme, mapColors, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const nodeFeatures = filteredNodes.map((node) => ({
      type: "Feature" as const,
      properties: {
        id: node.id,
        name: node.name,
        node_type: node.node_type,
        // A balancing zone with no trading point: a small grey dot, never a hub's mark.
        zone_only: isZoneOnly(node),
        country: node.country,
        capacity_boe_d: node.capacity_boe_d,
        source_system: node.source_system ?? "",
        source_reference: node.source_reference ?? "",
        data_quality: node.data_quality ?? "",
        coordinate_quality: propertyText(node.metadata_json?.coordinate_quality, node.data_quality ?? "unknown"),
        coordinate_source: propertyText(node.metadata_json?.coordinate_source, "unknown"),
      },
      geometry: {
        type: "Point" as const,
        coordinates: toMapCoordinates(node.lon, node.lat),
      },
    }));
    const verifiedEdgeFeatures = verifiedPipelineLines.map((line) => {
      const metadata = line.edge?.metadata_json ?? {};
      const capacity = Number(metadata.capacity_mwh_d ?? metadata.firm_capacity_mwh_d ?? 0);
      const flow = Number(metadata.live_physical_flow_mwh_d ?? 0);
      const utilization = Number(metadata.utilization_pct ?? (capacity > 0 ? flow / capacity : 0));
      return {
        type: "Feature" as const,
        properties: {
          id: line.id,
          from_node_id: line.from.id,
          to_node_id: line.to.id,
          display_kind: line.displayKind,
          geometry_basis: line.geometryBasis,
          geometry_verification: line.displayKind === "verified_pipeline" ? "verified" : "schematic",
          name: String(metadata.name ?? ""),
          is_schematic_corridor: false,
          operator: String(metadata.operator ?? ""),
          capacity_mwh_d: capacity,
          live_flow_mwh_d: flow,
          utilization_pct: utilization,
          matters: matteringLineIds.has(line.id),
          edge_type: line.edge?.edge_type ?? "",
          // The pair of market areas (or market area and pipeline) a market-area link joins:
          // the hover card lists every point on that border.
          joins: JSON.stringify(Array.isArray(metadata.joins) ? [...metadata.joins].sort() : []),
          point_key: String(metadata.point_key ?? ""),
        },
        geometry: {
          type: "LineString" as const,
          coordinates: line.geometryCoordinates.map(([lon, lat]) => toMapCoordinates(lon, lat)),
        },
      };
    });
    // The interconnection point of each drawn connection, as a small node on the line.
    const adjacencyPointFeatures = [
      ...new Map(
        verifiedPipelineLines
          .filter((line) => line.displayKind === "network_link")
          .flatMap((line) => [line.from, line.to])
          .filter((node) => node.node_type !== "hub")
          .map((node) => [node.id, node]),
      ).values(),
    ].map((node) => ({
      type: "Feature" as const,
      properties: { id: node.id, name: node.name },
      geometry: { type: "Point" as const, coordinates: toMapCoordinates(node.lon, node.lat) },
    }));
    const indicativeEdgeFeatures = indicativeRouteLines.map((line) => {
      const metadata = line.edge?.metadata_json ?? {};
      return {
        type: "Feature" as const,
        properties: {
          id: line.id,
          from_node_id: line.from.id,
          to_node_id: line.to.id,
          route_id: line.routeId,
          route_leg_sequence: line.routeLegSequence,
          route_geometry_state: line.routeGeometryState,
          matters: matteringLineIds.has(line.id),
          display_kind: "indicative_route",
          geometry_basis: line.geometryBasis,
          geometry_verification: "unverified",
          is_schematic_corridor: true,
          geometry_classification: "indicative_schematic_corridor",
          geometry_warning: line.edge
            ? metadataString(metadata, "geometry_warning", t("map.indicative_route_warning"))
            : t("map.indicative_route_warning"),
        },
        geometry: {
          type: "LineString" as const,
          coordinates: line.geometryCoordinates.map(([lon, lat]) => toMapCoordinates(lon, lat)),
        },
      };
    });

    if (!map.getSource("verified-pipeline-lines")) {
      map.addSource("verified-pipeline-lines", {
        type: "geojson",
        data: { type: "FeatureCollection", features: verifiedEdgeFeatures },
      });
      map.addLayer({
        id: "verified-pipeline-lines",
        type: "line",
        source: "verified-pipeline-lines",
        filter: ["==", ["get", "display_kind"], "verified_pipeline"],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": routeLineColor(mapColors),
          // Thin context lines: utilisation still widens a busy pipe, but nothing shouts. A
          // route the book uses is drawn wider in the route colour.
          "line-width": [
            "case",
            ["==", ["get", "matters"], true],
            3,
            ["interpolate", ["linear"], ["get", "utilization_pct"], 0, 1.1, 0.65, 1.8, 0.9, 2.6],
          ],
          "line-opacity": 0.94,
        },
      });
      // A physical connection between two located points with no surveyed route: one quiet
      // straight dashed segment, so it never reads as a pipeline's path.
      map.addLayer({
        id: "network-link-lines",
        type: "line",
        source: "verified-pipeline-lines",
        filter: ["==", ["get", "display_kind"], "network_link"],
        layout: { "line-cap": "butt", "line-join": "round" },
        paint: {
          "line-color": linkLineColor(mapColors),
          "line-width": ["case", ["==", ["get", "matters"], true], 2.6, 1.6],
          "line-opacity": 0.85,
          "line-dasharray": [2.2, 1.6],
        },
      });
      // A wide transparent band over the dashes makes a connection easy to hover.
      map.addLayer({
        id: "network-link-hit",
        type: "line",
        source: "verified-pipeline-lines",
        filter: ["==", ["get", "display_kind"], "network_link"],
        paint: { "line-color": "rgba(0,0,0,0)", "line-width": 12 },
      });
      const hover = new Popup({ closeButton: false, closeOnClick: false, offset: 8, maxWidth: "320px" });
      map.on("mousemove", "network-link-hit", (event) => {
        const props = event.features?.[0]?.properties;
        if (!props) return;
        map.getCanvas().style.cursor = "pointer";
        hover.setLngLat(event.lngLat).setHTML(borderCardRef.current(props)).addTo(map);
      });
      map.on("mouseleave", "network-link-hit", () => {
        map.getCanvas().style.cursor = "";
        hover.remove();
      });
    } else {
      (map.getSource("verified-pipeline-lines") as GeoJSONSource).setData({
        type: "FeatureCollection",
        features: verifiedEdgeFeatures,
      });
    }
    if (upsertSource(map, "adjacency-points", { type: "FeatureCollection", features: adjacencyPointFeatures })) {
      map.addLayer({
        id: "adjacency-points",
        type: "circle",
        source: "adjacency-points",
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 2.5, 7, 4],
          "circle-color": mapColors.link,
          "circle-stroke-color": mapColors.stroke,
          "circle-stroke-width": 1,
          "circle-opacity": 0.9,
        },
      });
    }

    if (!map.getSource("indicative-route-lines")) {
      map.addSource("indicative-route-lines", {
        type: "geojson",
        data: { type: "FeatureCollection", features: indicativeEdgeFeatures },
      });
      map.addLayer({
        id: "indicative-route-lines",
        type: "line",
        source: "indicative-route-lines",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": mapColors.route,
          "line-width": 3.2,
          "line-opacity": 0.62,
          "line-dasharray": [2.2, 2.4],
        },
      });
    } else {
      (map.getSource("indicative-route-lines") as GeoJSONSource).setData({
        type: "FeatureCollection",
        features: indicativeEdgeFeatures,
      });
    }

    if (!map.getSource("highlighted-route-segments")) {
      map.addSource("highlighted-route-segments", {
        type: "geojson",
        data: { type: "FeatureCollection", features: highlightedRouteSegmentFeatures },
      });
      map.addLayer({
        id: "highlighted-route-verified",
        type: "line",
        source: "highlighted-route-segments",
        filter: ["==", ["get", "display_kind"], "verified_pipeline"],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": mapColors.edge,
          "line-width": 6,
          "line-opacity": 0.98,
        },
      });
      map.addLayer({
        id: "highlighted-route-indicative",
        type: "line",
        source: "highlighted-route-segments",
        filter: ["==", ["get", "display_kind"], "indicative_route"],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": mapColors.route,
          "line-width": 5,
          "line-opacity": 0.78,
          "line-dasharray": [2.4, 2.6],
        },
      });
    } else {
      (map.getSource("highlighted-route-segments") as GeoJSONSource).setData({
        type: "FeatureCollection",
        features: highlightedRouteSegmentFeatures,
      });
    }

    if (!map.getSource("nodes")) {
      map.addSource("nodes", {
        type: "geojson",
        data: { type: "FeatureCollection", features: nodeFeatures },
        cluster: true,
        clusterMaxZoom: 6,
        clusterRadius: 34,
      });
      map.addLayer({
        id: "node-clusters",
        type: "circle",
        source: "nodes",
        filter: ["has", "point_count"],
        paint: {
          "circle-color": mapColors.node,
          "circle-radius": ["step", ["get", "point_count"], 9, 25, 12, 100, 15],
          "circle-stroke-color": mapColors.stroke,
          "circle-stroke-width": 2,
          "circle-opacity": 0.88,
        },
      });
      map.addLayer({
        id: "node-cluster-count",
        type: "symbol",
        source: "nodes",
        filter: ["has", "point_count"],
        layout: {
          "text-field": ["get", "point_count_abbreviated"],
          "text-size": 11,
          "text-font": labelFont(mapTileProvider.id),
          // A count always shows inside its circle, and never pushes a basemap name away.
          "text-allow-overlap": true,
          "text-ignore-placement": true,
        },
        paint: { "text-color": mapColors.stroke },
      });
      map.addLayer({
        id: "nodes-circle",
        type: "circle",
        source: "nodes",
        filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-radius": ["case", ["get", "zone_only"], 3, ["==", ["get", "node_type"], "hub"], 6, 3.5],
          "circle-color": [
            "case",
            ["get", "zone_only"],
            mapColors.zone,
            [
              "match",
              ["get", "node_type"],
              "hub",
              mapColors.hub,
              "lng",
              mapColors.lng,
              "interconnection",
              mapColors.interconnection,
              "entry_point",
              mapColors.interconnection,
              mapColors.node,
            ],
          ],
          "circle-stroke-color": mapColors.stroke,
          "circle-stroke-width": [
            "case",
            ["==", ["get", "coordinate_quality"], "display_approximation"],
            2.2,
            1.5,
          ],
          "circle-opacity": [
            "case",
            ["==", ["get", "coordinate_quality"], "display_approximation"],
            0.74,
            0.96,
          ],
        },
      });
      map.on("click", "node-clusters", (event) => {
        const feature = event.features?.[0];
        const clusterId = Number(feature?.properties?.cluster_id);
        if (!feature || !Number.isFinite(clusterId)) return;
        const coordinates = (feature.geometry as { coordinates?: [number, number] }).coordinates;
        if (!coordinates) return;
        const source = map.getSource("nodes") as GeoJSONSource;
        void source.getClusterExpansionZoom(clusterId).then((zoom) => {
          focusOn(map, coordinates, zoom);
        });
      });
      map.on("mouseenter", "node-clusters", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "node-clusters", () => {
        map.getCanvas().style.cursor = "";
      });
      map.on("click", "nodes-circle", (event) => {
        const feature = event.features?.[0];
        if (!feature) return;
        const props = feature.properties ?? {};
        const nodeId = propertyText(props.id, "");
        const pointAt = (feature.geometry as { coordinates?: [number, number] }).coordinates;
        if (pointAt) focusOn(map, pointAt, Math.max(map.getZoom(), 7));
        // The docked card is the map's quick context; it hands the point to the canonical
        // Inspector for full detail (see MapDetailPanel's "Inspect").
        setSelection(selectForRef.current(nodeId, propertyText(props.node_type, "")));
      });
      map.on("mouseenter", "nodes-circle", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "nodes-circle", () => {
        map.getCanvas().style.cursor = "";
      });
    } else {
      (map.getSource("nodes") as GeoJSONSource).setData({
        type: "FeatureCollection",
        features: nodeFeatures,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filteredNodes, highlightedRouteSegmentFeatures, indicativeRouteLines, mapColors, mapReady, onInspectNode, t, verifiedPipelineLines]);

  // The open reference trunk lines (SciGRID_gas), faint, under the connections: the general
  // direction pipes run. Network view with Routes on; never selectable, never priced.
  const [contextPipes, setContextPipes] = useState<ContextPipelineCollection | null>(null);
  useEffect(() => {
    let live = true;
    void loadContextPipelines().then((data) => {
      if (live) setContextPipes(data);
    });
    return () => {
      live = false;
    };
  }, []);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !contextPipes) return;
    const data = projectContextPipelines(contextPipes, toMapCoordinates);
    const source = map.getSource("context-pipelines") as GeoJSONSource | undefined;
    if (source) source.setData(data);
    else {
      map.addSource("context-pipelines", { type: "geojson", data, attribution: CONTEXT_PIPELINES_ATTRIBUTION });
      map.addLayer(
        {
          id: "context-pipelines",
          type: "line",
          source: "context-pipelines",
          layout: { "line-cap": "round", "line-join": "round" },
          paint: {
            "line-color": linkLineColor(mapColors),
            "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.5, 6, 0.9, 9, 1.4],
            // Context, not content: quieter than the priced routes and our positions.
            "line-opacity": effectiveTheme === "dark" ? 0.24 : 0.16,
          },
        },
        map.getLayer("verified-pipeline-lines") ? "verified-pipeline-lines" : undefined,
      );
    }
    map.setLayoutProperty(
      "context-pipelines",
      "visibility",
      showContextRoutes && view === "network" ? "visible" : "none",
    );
    map.setPaintProperty("context-pipelines", "line-color", linkLineColor(mapColors));
    map.setPaintProperty("context-pipelines", "line-opacity", effectiveTheme === "dark" ? 0.24 : 0.16);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contextPipes, effectiveTheme, mapColors, mapReady, showContextRoutes, view]);
}
