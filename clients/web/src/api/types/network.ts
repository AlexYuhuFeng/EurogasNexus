/** Gas network topology, map layers, native physical flows/capacity, tariffs, and route-cost DTOs. */

import type { FigureProvenanceDTO } from "./core";
import type { LngEntityDTO, MapCargoDTO, MapRegasSlotDTO, StorageEntityDTO } from "./lng";
import type { BookRelevanceDTO, MapContractDTO } from "./portfolio";
import type { PipelineHealthSourceDTO, SourceTierDTO } from "./sources";

export interface NodeDTO {
  id: string; name: string; node_type: string; country: string;
  lat: number; lon: number; capacity_boe_d: number | null;
  source_system?: string | null; source_dataset?: string | null;
  source_reference?: string | null; source_record_id?: string | null;
  data_quality?: string | null;
  metadata_json?: Record<string, unknown> | null;
}

export interface EdgeDTO {
  id: string; from_node_id: string; to_node_id: string;
  edge_type: string; length_km: number | null;
  source_system?: string | null; source_dataset?: string | null;
  source_reference?: string | null; source_record_id?: string | null;
  data_quality?: string | null;
  metadata_json?: Record<string, unknown> | null;
}

export interface FacilityDTO {
  id: string; name: string; facility_type: string; country: string;
  lat: number; lon: number; capacity_boe_d: number | null;
  source_system?: string | null; source_dataset?: string | null;
  source_reference?: string | null; source_record_id?: string | null;
  data_quality?: string | null;
  metadata_json?: Record<string, unknown> | null;
}

export interface PipelineHealthDTO {
  generated_at_utc: string;
  sources: PipelineHealthSourceDTO[];
  quote_freshness: Record<string, {
    count_recent_5m: number;
    latest_observed_at_utc: string | null;
  }>;
  latest_opportunity_detected_at_utc: string | null;
  open_alerts: number;
}

/**
 * One exact native-rate payload from the backend `entsog-native-units-v1`
 * normalizer. Every numeric token stays a string: the web client renders the
 * backend's exact decimal, it never converts or re-rounds it.
 */
export interface NativeRateDTO {
  value_text: string;
  unit_text: string;
  native_value: string;
  normalized_unit: string;
  quantity_kind: "energy" | "volume";
  rate_basis: "day" | "hour";
  energy_kwh_per_day: string | null;
  volume_mcm_per_day: string | null;
  normalizer_version: "entsog-native-units-v1";
}

export interface NativePhysicalFetchOptions {
  /** Optional ENTSOG point identifier; surrounding whitespace is trimmed. */
  pointId?: string;
  /**
   * Inclusive lower bound. ISO 8601 with an explicit timezone (`Z` or `+-HH:MM`).
   * Must be supplied together with `toUtc`.
   */
  fromUtc?: string;
  /**
   * Exclusive upper bound. ISO 8601 with an explicit timezone (`Z` or `+-HH:MM`).
   * Must be supplied together with `fromUtc` and be later than it.
   */
  toUtc?: string;
  /** Page size, an integer from 1 to 2000. Defaults to 200. */
  limit?: number;
  signal?: AbortSignal;
}

export interface RouteEligibilityDTO {
  route_id: string; from_node_id: string; to_node_id: string;
  eligibility: string; confidence: number; constraints: string[];
}

export interface RouteCandidateDTO {
  route_id: string; route_name: string; start_point_name: string; target_point_name: string;
  business_model: string; route_legs: Array<Record<string, unknown>>;
  required_entry_point_name: string | null; required_exit_point_name: string | null;
  required_tso_access: string[]; source_systems: string[];
}

export interface TsoTariffDTO {
  tariff_id: string; document_id: string; country: string; tso: string; market_area: string;
  gas_year: string; point_id: string; source_point_name: string; direction: string;
  capacity_product: string; firmness: string; tariff_value: number; currency: string; unit: string;
  effective_from: string; effective_to?: string | null; tariff_status: string;
  source_table: string; source_page?: number | null; source_refs: string[]; manual_review_required: boolean;
}

/** The marginal transport cost of a prompt spread (quant review 2026-11-26). */
export interface MarginalRouteCostDTO {
  product: string;
  capacity: number | null;
  commodity: number | null;
  fuel_pct: number | null;
  fuel: number | null;
  flow_not_held: string[];
  total: number | null;
  /** What a desk that already holds capacity pays: the flow charges only. */
  holder: number | null;
  /** Whether the firm's bookings cover the route (all legs, part of it, none); newer servers. */
  capacity_held?: "all" | "part" | "none";
  sunk_capacity: { product: string; load_factor: number; value: number | null; complete: boolean } | null;
}

export interface TsoTariffsResultDTO {
  scope: string; data_source: string; tariffs: TsoTariffDTO[];
}

/**
 * One candidate in a route-comparison request.
 *
 * `manual_cost` is an explicit value or null for unknown. It is never defaulted
 * to zero. A `*_gbp_mwh` value is already GBP/MWh and travels with that identity.
 */
export interface RouteRecommendationCandidateDTO {
  route_id: string;
  route_name: string;
  destination_market?: string | null;
  sale_price?: number | null;
  price_currency?: string | null;
  price_unit?: string | null;
  required_tso_access?: string[];
  available_capacity_mwh_per_day?: number | null;
  capacity_status?: string | null;
  manual_cost?: number | null;
  cost_currency?: string | null;
  cost_unit?: string | null;
  /** Source-option date carried as evidence; the request-level date governs. */
  tariff_applicability_date?: string | null;
  /** Caller provenance only; the backend echoes it as unverified input. */
  source_refs?: string[];
}

export interface RouteRecommendationRequestDTO {
  request_id: string; source_point_id: string; target_point_id?: string | null;
  required_quantity_mwh_per_day: number; gas_year: string;
  /**
   * Explicit delivery gas day the selected tariffs must cover, or null.
   * The Web builder carries the caller's current canonical gas day here; null
   * is "not assessed" and is never replaced with a clock or metadata instant.
   */
  tariff_applicability_date?: string | null;
  capacity_product: string; firmness: string; company_accessible_tsos?: string[] | null;
  candidates: Array<Record<string, unknown>>;
}

export interface RouteRecommendationResultDTO {
  request_id: string; status: string; total_requested_mwh_per_day: number;
  total_allocated_mwh_per_day: number; unallocated_mwh_per_day: number;
  allocations: Array<{
    route_id: string; route_name: string; destination_market?: string | null;
    allocated_mwh_per_day: number; route_cost?: number | null;
    currency?: string | null; unit?: string | null; sale_price?: number | null;
    netback?: number | null;
    /** Backend tariff references plus caller refs prefixed `unverified_input:`. */
    source_refs?: string[];
    /** Caller refs exactly as supplied; unverified and non-binding. */
    unverified_input_source_refs?: string[];
    rationale: string[];
  }>;
  excluded_routes: Array<Record<string, unknown>>;
  warnings: string[]; assumptions: string[];
  /** The explicit date the tariffs were selected for, or null when not assessed. */
  tariff_applicability_date?: string | null;
  research_only: boolean; human_review_required: boolean;
}

export interface MapLocationDTO {
  lon: number;
  lat: number;
  ref_id?: string;
  ref_kind?: "node" | "facility";
  match?: "eic" | "name" | "feed";
  coordinate_quality?: string;
  country?: string | null;
}

export interface MapOutageDTO {
  event_id: string;
  facility_name: string;
  asset_type: string;
  event_type: string;
  status: "active" | "scheduled";
  start_utc: string;
  end_utc: string | null;
  balancing_zone: string;
  unit: string;
  technical_capacity: number | null;
  unavailable_capacity: number | null;
  unavailable_gwh_d: number | null;
  unavailable_share: number | null;
  description: string;
  market_participant: string;
  source_system: string;
  location: MapLocationDTO;
}

export interface MapPointFlowDTO {
  point_id: string;
  point_name: string;
  direction: string;
  /** The closed gas day shown (its calendar date); the open day is never shown. */
  gas_day?: string | null;
  gas_day_start_utc: string | null;
  gas_day_end_utc?: string | null;
  value: number | null;
  unit: string;
  gwh_d: number | null;
  source_system: string;
  /** ENTSOG operator whose report is shown; direction is relative to its system. */
  operator_key?: string | null;
  location: MapLocationDTO;
}

/** What a cargo's ETA rests on (LNG-2; on the map since MAP-1). */
export interface MapEtaBasisDTO {
  /** master_notice, ais_declared, feed_estimate, schedule, manual, contract_window or null. */
  basis: string | null;
  confidence: "high" | "medium" | "low" | null;
  source: string | null;
  recorded_at_utc: string | null;
  text: string;
}

/** A published figure at a site, with its source and gas day (MAP-1). */
export interface MapAssetCapacityDTO {
  direction: string;
  capacity_type: "firm_technical";
  gwh_d: number;
  gas_day: string;
  operator_key: string | null;
  source_system: string;
  observed_at_utc: string | null;
  basis: "published";
}

export interface MapAssetFlowDTO {
  direction: string;
  gwh_d: number;
  gas_day: string | null;
  operator_key: string | null;
  source_system: string;
}

/** GIE inventory: the site's own row, or its country's (said as such). */
export interface MapAssetStockDTO {
  basis: "site" | "country_aggregate";
  scope: string;
  dataset: string;
  gas_day: string;
  inventory_twh: number | null;
  working_capacity_twh?: number | null;
  fill_pct?: number | null;
  injection_twh_d?: number | null;
  withdrawal_twh_d?: number | null;
  dtmi_twh?: number | null;
  send_out_twh_d?: number | null;
  source_system: string;
  observed_at_utc: string | null;
  freshness: string;
}

/** An LNG terminal or storage site at its reference point (MAP-1). */
export interface MapAssetDTO {
  asset_id: string;
  kind: "lng_terminal" | "storage";
  name: string;
  country: string | null;
  eic: string | null;
  location: MapLocationDTO;
  capacity: MapAssetCapacityDTO[];
  flow: MapAssetFlowDTO[];
  stock: MapAssetStockDTO | null;
}

/** One stored closed gas day of point flows, for the map's time scrubber (MAP-1). */
export interface MapFlowDayDTO {
  gas_day: string;
  flows: Array<{
    point_id: string;
    ref_id: string | null;
    direction: string;
    gwh_d: number;
    operator_key: string | null;
    source_system: string;
  }>;
}

export interface MapUnlocatedPointDTO {
  point_key: string;
  point_name: string;
  countries: string[];
  operators: string[];
  reason: string;
}

export interface MapSituationDTO {
  as_of_utc: string;
  outages: MapOutageDTO[];
  flows: MapPointFlowDTO[];
  /** How the flow shown at each point was chosen (closed gas day, one operator). */
  flow_rule?: string;
  contracts: MapContractDTO[];
  cargoes: MapCargoDTO[];
  regas_slots: MapRegasSlotDTO[];
  /** `network_points` and `flows` on newer servers: points with no published position. */
  unlocated: Record<"outages" | "contracts" | "cargoes" | "regas_slots", number> &
    Partial<Record<"network_points" | "flows", number>>;
  /** Network points the reference knows but no source places (newer servers). */
  unlocated_network_points?: MapUnlocatedPointDTO[];
  /** Outages no source places, with why (newer servers). */
  unlocated_outages?: Array<{ event_id: string; facility_name: string; facility_id: string; market_participant?: string | null; reason: string }>;
  /** Outages at a facility GIE identifies but no accepted source positions (newer servers). */
  known_facility_outages?: Array<{
    facility_eic: string;
    facility_name: string | null;
    country: string | null;
    operator: string | null;
    /** `no_published_position`, or `outside_reference_network` (no reference point in that country). */
    reason: string;
    outages: number;
    event_ids: string[];
    /** Sites of a virtual storage group the reviewed alias table tied to it (newer servers). */
    sites?: string[];
  }>;
  /** Counts of everything the caller may see, placed on the map or not. */
  totals?: Record<"outages_active" | "outages_scheduled" | "contracts" | "cargoes" | "regas_slots", number> &
    Partial<Record<"network_points", number>>;
  positions_included: boolean;
  /**
   * The market LNG vessel feed: whether the caller holds the licensed vessel-feed entitlement
   * (Kpler or an AIS provider), how many market cargoes are visible, how many simulated.
   */
  vessel_feed?: { entitled: boolean | null; market_cargoes: number; simulated: number; families: string[] };
  /** The "Our book" view's relevance classes (design basis 2, J.5); newer servers. */
  book_relevance?: BookRelevanceDTO | null;
  /** MAP-1: terminals and storage sites with the figures the platform holds (newer servers). */
  assets?: MapAssetDTO[];
  asset_rule?: string;
  /** MAP-1: every stored closed gas day of point flows, oldest first (newer servers). */
  flow_days?: MapFlowDayDTO[];
}

/** One series of `GET /api/fundamentals/flows`: energy landed (GWh/d, 7-day mean) against history. */
export interface FlowEntityDTO {
  code: string;
  name: string;
  scope: "norway" | "uk_terminal" | null;
  simulated: boolean;
  as_of: string;
  flow_7d_gwh_d: number | null;
  flow_day_gwh_d: number | null;
  vs_last_year: { day: string; flow_7d_gwh_d: number | null; diff_gwh_d: number | null };
  history: StorageEntityDTO["history"];
  vs_average: LngEntityDTO["vs_average"];
  spark: { day: string; flow_7d_gwh_d: number | null }[];
  season?: StorageEntityDTO["season"];
  /** The source systems the series was read from, and the server's name for them. */
  sources?: string[];
  source_label?: string;
}

export interface HedgeApprovalMonthDTO {
  month: string;
  contract_mwh: number;
  hedged_mwh: number;
  hedge_pct: number;
  room_mwh: number | null;
}

export interface HedgeApprovalRowDTO {
  contract_id: string;
  contract_name: string;
  min_hedge_ratio_pct: number | null;
  max_hedge_ratio_pct: number | null;
  approval_ref: string | null;
  valid_until: string | null;
  hedge_range: string | null;
  months: HedgeApprovalMonthDTO[];
  breaches: string[];
  /** The same breaches as declared notes, each naming its contract (newer servers). */
  breach_notes?: { code: string; params?: Record<string, unknown>; text?: string }[];
  status: "ok" | "breach" | "expired";
  linked_trades: number;
  contract_found: boolean;
  notes: string | null;
  updated_by: string;
  provenance?: FigureProvenanceDTO;
}

export interface HedgeApprovalInput {
  min_hedge_ratio_pct: number | null;
  max_hedge_ratio_pct: number | null;
  approval_ref: string | null;
  valid_until: string | null;
  notes: string | null;
  change_reason?: string;
}

/** TAR-1: one version of one public tariff (GET /api/tariffs). */
export interface TariffVersionDTO {
  tariff_key: string;
  version: number;
  version_id: string;
  change_kind: "first" | "revised" | "status_change" | "withdrawn";
  status: "INDICATIVE" | "FINAL";
  /** Why it has that status: operator_stated, nc_tar_tariff_in_force, nc_tar_yearly_auction_held, nc_tar_before_yearly_auction (NC TAR Art. 29, re-read as of the instant asked), figures_disagree, reviewed, awaiting_review. */
  status_basis: string;
  status_change: string | null;
  data_class: "sourced" | "indicative";
  publisher_id: string;
  publisher_name: string;
  facility_kind: "point" | "terminal" | "storage";
  facility_id: string;
  facility_name: string;
  operator: string;
  country: string | null;
  market_area: string | null;
  direction: string | null;
  product: string;
  duration: string | null;
  firmness: string | null;
  value: number | null;
  by_class: Record<string, number> | null;
  unit: string;
  currency: string;
  period_from: string;
  period_to: string | null;
  published_at_utc: string | null;
  retrieved_at_utc: string;
  recorded_at_utc: string;
  superseded_at_utc: string | null;
  source_url: string;
  source_ref: string;
  content_hash: string;
  event_id: string | null;
  withdrawn: boolean;
  /** TAR-2: the tariff year it belongs to, e.g. "GY 2026/27" or "CY 2027". */
  tariff_year?: string;
  /** TAR-2: the rule that set the status, in words, when a rule set it. */
  status_rule?: string | null;
  /** TAR-2: recorded in the last few days (a first, revised or newly final figure). */
  new?: boolean;
  /** TAR-2: false when the publisher states no publication date (the record time stands in; none is invented). */
  published_at_stated?: boolean;
}

/** TAR-2: one tariff year of one facility and product, both versions side by side (GET /api/tariffs/years). */
export interface TariffYearDTO {
  tariff_year: { label: string; convention: string; first_gas_day: string; last_gas_day: string };
  direction: string | null;
  product: string;
  firmness: string | null;
  operator: string;
  period_from: string;
  period_to: string | null;
  INDICATIVE: TariffVersionDTO | null;
  FINAL: TariffVersionDTO | null;
  versions: number;
  /** The version a valuation as of the instant asked uses: final once held, else indicative. */
  used: "INDICATIVE" | "FINAL" | null;
  used_version_id: string | null;
}

/** TAR-2: one layer of a capacity cost: contracted, public or not held. */
export interface CapacityCostLayerDTO {
  layer: "contracted" | "public" | "not_held";
  reference: string | null;
  quantity: number;
  unit: string;
  unit_cost: number | null;
  cost: number | null;
  currency: string | null;
  first_gas_day?: string;
  last_gas_day?: string;
  /** CONTRACTED, FINAL, INDICATIVE or NOT_HELD. */
  status: string;
  status_basis?: string;
  tariff_year?: string;
  version_id?: string;
  published_at?: string | null;
  recorded_at?: string | null;
  booking_id?: string;
  acquired_via?: string;
  contracted_price?: string;
  public_price?: string;
  how_bought?: string;
  premium?: number;
  source?: string;
  reason?: string;
}

/** TAR-2: a capacity requirement priced contracted before public (GET /api/capacity/cost). */
export interface CapacityCostDTO {
  kind: "pipeline" | "terminal";
  precedence?: string;
  order?: string[];
  order_source?: string;
  sources?: SourceTierDTO[];
  layers: CapacityCostLayerDTO[];
  covered?: Record<string, number>;
  unit?: string;
  total_quantity?: number;
  total_cost: number | null;
  unit_cost?: number | null;
  currency?: string | null;
  complete: boolean;
  indicative?: boolean;
  issues?: string[];
}

/** TAR-2: one resolved figure (an FX rate) with the sources in precedence order (GET /api/pricing/fx-rate). */
export interface ResolvedRateDTO {
  kind: string;
  context: string;
  as_of: string;
  value: number | null;
  used_tier: string | null;
  source: string | null;
  order: string[];
  order_source: string;
  sources: SourceTierDTO[];
  from?: string;
  to?: string;
}

/** TAR-1: one publisher in the tariff publisher registry, with its read state. */
export interface TariffPublisherDTO {
  publisher_id: string;
  name: string;
  kind: string;
  countries: string[];
  page_url: string;
  api_url: string | null;
  access: "api" | "rule" | "parsed" | "manual";
  automated: boolean;
  reuse: "permitted" | "needs_firm_terms" | "not_reviewed";
  publishes: string[];
  terms: string;
  poll_minutes: number | null;
  season_poll_minutes: number | null;
  stale_after_minutes: number | null;
  notes: string;
  checked_on: string;
  state: "current" | "stale" | "never_read" | "manual" | "excluded" | "unknown";
  last_read_at_utc?: string | null;
  last_changed_at_utc?: string | null;
  next_poll_minutes?: number | null;
  tariffs_final?: number | null;
  tariffs_indicative?: number | null;
  notices?: number | null;
  missed_publications?: { operator: string; next_period_from: string; deadline: string }[];
  readable?: boolean;
}

/** TAR-1: one upcoming capacity window (GET /api/capacity/notices). */
export interface CapacityNoticeDTO {
  notice_key: string;
  publisher_id: string;
  publisher_name: string;
  kind: "auction" | "lng_slot" | "secondary_capacity";
  basis: "rule_derived" | "published";
  product: string;
  title: string;
  facility_kind: string | null;
  facility_id: string | null;
  facility_name: string | null;
  opens_at_utc: string;
  closes_at_utc: string | null;
  offers_from: string | null;
  offers_to: string | null;
  quantity: number | null;
  quantity_unit: string | null;
  state: string;
  source_url: string;
  published_at_utc: string | null;
  retrieved_at_utc: string;
  changed_at_utc: string;
  revision: number;
  opens_in_days: number;
}

export interface TariffPublicationDTO {
  publication_id: string;
  tso: string;
  country: string | null;
  gas_year: string;
  status: "expected" | "indicative" | "final";
  url: string | null;
  published_on: string | null;
  last_checked_at_utc: string | null;
  changed_at_utc: string | null;
  reviewed_at_utc: string | null;
  reviewed_by: string | null;
  note: string | null;
  state: string;
  severity: "ok" | "watch" | "breach";
  final_due: string | null;
  message: string;
}

export interface StorageFacilityInputDTO {
  initial_inventory_mwh: number;
  minimum_inventory_mwh: number;
  maximum_inventory_mwh: number;
  maximum_injection_mwh: number;
  maximum_withdrawal_mwh: number;
  injection_efficiency?: number;
  withdrawal_efficiency?: number;
  injection_cost_gbp_mwh?: number;
  withdrawal_cost_gbp_mwh?: number;
  terminal_inventory_mwh?: number | null;
}

/** One import supply corridor (GET /api/reference-network/supply-corridors). */
export interface SupplyCorridorDTO {
  id: string;
  /** The landing point's flow series also carries other gas: its whole flow is not the corridor's. */
  shared_entry_point?: boolean;
  name: string;
  group: string;
  source_country: string;
  source: { place: string; lon: number; lat: number; position_quality: string };
  operator: { operator_key: string; name: string; basis?: string } | null;
  landing_points: Array<{ point_key: string; name: string; node_id: string | null; lon: number; lat: number }>;
  into_market_areas: string[];
  capacity: { firm_technical_kwh_d: number | null; gas_day: string | null; citation: string | null } | null;
  status: "in_service" | "out_of_service" | "not_published";
  since: string | null;
  since_basis?: string | null;
  status_source: { citation: string | null; last_flow_day?: string | null } | null;
  geometry: { basis: "reference_pipeline_direction" | "schematic"; coordinates: Array<[number, number]> };
  flow_series: Array<{ point_key: string; operator_key: string; latest_flow: { energy_gwh_d: number; gas_day_start_utc: string; source_system: string } | null }>;
  /** Sum of the entry series' latest stored flow; null means not published (never zero). */
  latest_flow_gwh_d: number | null;
}

export interface SupplyCorridorsDTO {
  corridors: SupplyCorridorDTO[];
  gas_day: string | null;
  source: { attribution?: string | null } | null;
  flow_rule?: string;
}

/** A transmission leg the tariff register cannot price this gas year (`GET /api/route-cost/tariff-entries`). */
export interface TariffMissingLegDTO {
  kind: "crossing" | "LNG" | "Norway";
  point_key: string;
  point_name: string;
  tso: string | null;
  direction: "ENTRY" | "EXIT";
  role: string;
  can_be_entered: boolean;
  why_not: string | null;
  blocks: string[];
  /** Supply entries: the market areas the point feeds. */
  into?: string[];
  drawn: boolean;
  gas_year: string;
}

/** An operator-published transmission charge an administrator entered (four eyes). */
export interface TariffEntryDTO {
  entry_id: string;
  state: "CANDIDATE" | "REVIEWED" | "RETIRED" | "WITHDRAWN";
  operator_key: string | null;
  tso: string;
  point_id: string;
  point_name: string;
  direction: "ENTRY" | "EXIT";
  capacity_product: string;
  firmness: string;
  tariff_value: number;
  unit: string;
  currency: string;
  valid_from: string;
  valid_to: string;
  gas_year: string;
  published_status: "FINAL" | "INDICATIVE";
  source_url: string;
  published_on: string;
  source_location: string;
  note: string | null;
  recorded_by: string;
  recorded_at_utc: string;
  reviewed_by: string | null;
  reviewed_at_utc: string | null;
  closed_by: string | null;
  closed_at_utc: string | null;
  closed_reason: string | null;
}

export interface TariffEntryChoicesDTO {
  operators: { operator_key: string; name: string; country: string }[];
  points: {
    point_key: string;
    name: string;
    country: string;
    kind: string;
    operators: { operator_key: string; directions: ("ENTRY" | "EXIT")[] }[];
  }[];
  products: string[];
  firmness: string[];
}

export interface TariffEntriesViewDTO {
  missing: TariffMissingLegDTO[];
  entries: TariffEntryDTO[];
  counts: { candidate: number; reviewed: number; retired: number };
  choices: TariffEntryChoicesDTO;
}

export interface TariffEntryRequestDTO {
  operator_key: string;
  point_key: string;
  direction: "ENTRY" | "EXIT";
  capacity_product: string;
  firmness: string;
  tariff_value: number;
  unit: string;
  currency: string;
  valid_from: string;
  valid_to: string;
  published_status: "FINAL" | "INDICATIVE";
  source_url: string;
  published_on: string;
  source_location: string;
  note?: string | null;
}

/** One version of a voyage distance the firm holds (CP-12 `freight_route`). */
export interface FreightRouteDTO {
  route_id: string;
  version: number;
  load_port: string;
  discharge_port: string;
  discharge_terminal_id: string | null;
  routing: "direct" | "suez" | "panama" | "cape";
  distance_nm: number;
  canal: "none" | "suez" | "panama";
  source: string;
  recorded_by: string;
  recorded_at_utc: string | null;
  provenance?: FigureProvenanceDTO;
}
