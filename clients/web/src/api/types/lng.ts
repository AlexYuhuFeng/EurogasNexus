/** LNG terminals, tariffs, cargo economics, cargo plans, disruption options, and fundamentals DTOs. */

import type { ServerNote } from "@/app/warningLabel";
import type { ApiMeta, FigureProvenanceDTO, SetupItemDTO } from "./core";
import type { PipelineOutageSupplyDTO } from "./market";
import type { FlowEntityDTO, MapEtaBasisDTO, MapLocationDTO } from "./network";
import type { TodayEmptyDTO, TodayFigureDTO } from "./portfolio";

export interface LngObsDTO {
  observation_id: string; terminal_id: string; terminal_name: string;
  country?: string; inventory_twh: number | null; send_out_twh_d: number | null;
  dtmi_twh?: number | null; period_start_utc?: string; period_end_utc?: string; observed_at_utc?: string;
  source_system?: string; source_reference?: string; freshness?: string;
}

export interface TodayFundamentalsRowDTO {
  key: "fundamentals";
  title: string;
  populated: boolean;
  empty: TodayEmptyDTO | null;
  storage:
    | {
        latest: TodayFigureDTO;
        inventory_twh: number;
        unit: string;
        series: { day: string; inventory_twh: number; fill_pct: number | null }[];
        /** About four months of fill against the same gas days a year earlier. */
        season?: { day: string; fill_pct: number | null; previous_year_fill_pct: number | null }[];
        /** The EU filling target: met at any point between window_open and deadline ("MM-DD"). */
        target?: { pct: number; window_open: string; deadline: string };
      }
    | { empty: TodayEmptyDTO };
  balance:
    | {
        latest: TodayFigureDTO;
        unit: string;
        series: {
          day: string;
          call_gwh: number;
          norway_gwh: number;
          lng_gwh: number;
          storage_net_withdrawal_gwh: number;
        }[];
        call_7d_avg_gwh?: number | null;
        lng_gwh?: number | null;
        lng_vs_yesterday_gwh?: number | null;
      }
    | { empty: TodayEmptyDTO };
  /** The storage fundamentals read for the EU (CP-04), as Today shows it. */
  storage_europe?: { region: unknown; countries: unknown[]; focus_countries: string[]; simulated: boolean } | { empty: TodayEmptyDTO };
}

export interface MapCargoDTO {
  cargo_id: string;
  vessel_name: string;
  vessel_imo: string | null;
  status: "loading" | "laden" | "discharging" | "delivered" | "ballast";
  load_port: string;
  departed_at_utc: string | null;
  destination_terminal: string | null;
  eta_utc: string | null;
  position_at_utc: string | null;
  volume_m3: number | null;
  energy_gwh: number | null;
  own: boolean;
  book_id: string | null;
  source_system: string;
  origin: MapLocationDTO | null;
  position: MapLocationDTO | null;
  destination: MapLocationDTO | null;
  track: Array<[number, number]>;
  /** When the vessel was at each track point (ISO, null when not reported); newer servers. */
  track_times?: Array<string | null>;
  /** MAP-1: "reported" when `position` is the feed's; null when no position was reported. */
  position_basis?: "reported" | null;
  /** MAP-1: what the ETA rests on (LNG-2's basis, confidence, source and when it was stored). */
  eta?: MapEtaBasisDTO | null;
}

export interface MapRegasSlotDTO {
  slot_id: string;
  terminal_name: string;
  window_start_utc: string;
  window_end_utc: string;
  active: boolean;
  send_out_gwh_d: number | null;
  energy_gwh: number | null;
  cargo_id: string | null;
  book_id: string | null;
  location: MapLocationDTO;
}

/** An outage or restriction touching the book, with how much of ours it touches. */
export interface BookDisruptionDTO {
  event_id: string;
  facility_name: string | null;
  status: "active" | "scheduled" | string | null;
  start_utc: string | null;
  end_utc: string | null;
  unavailable_gwh_d: number | null;
  simulated: boolean;
  /** "point": at its located point; "zone": no source positions it, placed at its zone's hub. */
  placement: "point" | "zone";
  hub: string | null;
  location: { lon: number; lat: number };
  touches: "ours" | "reachable" | "opportunity";
  contracts: string[];
  /** Delivery of the contracts touched (what is exposed), MWh/d. */
  affected_mwh_d: number;
  /** Active and touching our own contracts: the one mark on the map that pulses. */
  pulse: boolean;
}

/** North-west Europe balance: measured history and the component forecast. */
/** One entity of `GET /api/fundamentals/storage` (a region or a country). */
export interface StorageEntityDTO {
  code: string;
  name: string;
  simulated: boolean;
  sources: string[];
  /** The last gas day held. */
  as_of: string;
  received_at_utc: string | null;
  fill_pct: number | null;
  stock_twh: number | null;
  working_capacity_twh: number | null;
  day_change_pts: number | null;
  day_change_twh: number | null;
  week_change_pts: number | null;
  week_change_twh: number | null;
  injection_twh_d: number | null;
  withdrawal_twh_d: number | null;
  net_withdrawal_7d_twh_d: number | null;
  vs_last_year: { day: string; fill_pct: number | null; diff_pts: number | null };
  history: { mode: "none" | "lines" | "band"; years: string[]; label: string; history_from: string };
  vs_average: {
    years: number;
    label: string | null;
    mean_pct: number | null;
    low_pct: number | null;
    high_pct: number | null;
    diff_pts: number | null;
    range_position: number | null;
    outside: "below" | "above" | null;
  };
  target: { pct: number; window_open: string; deadline: string; gap_pts: number | null; days_to_target_at_7d_rate: number | null } | null;
  spark: { day: string; fill_pct: number | null }[];
  /** Only for the entities asked for in `season`. */
  season?: {
    axis: string[];
    gas_year: string;
    this_year: (number | null)[];
    last_year: { gas_year: string; values: (number | null)[] } | null;
    lines: { gas_year: string; values: (number | null)[] }[];
    band: { years: string[]; label: string; low: (number | null)[]; high: (number | null)[]; mean: (number | null)[] } | null;
  };
  /** The region only: what it is. */
  definition?: string;
}

/** One entity of `GET /api/fundamentals/lng`: send-out (GWh/d, 7-day mean) against history. */
export interface LngEntityDTO {
  code: string;
  name: string;
  simulated: boolean;
  sources: string[];
  as_of: string;
  send_out_7d_gwh_d: number | null;
  send_out_day_gwh_d: number | null;
  inventory_twh: number | null;
  inventory_pct_of_dtmi: number | null;
  vs_last_year: { day: string; send_out_7d_gwh_d: number | null; diff_gwh_d: number | null };
  history: StorageEntityDTO["history"];
  vs_average: {
    years: number;
    mean_gwh_d: number | null;
    low_gwh_d: number | null;
    high_gwh_d: number | null;
    diff_gwh_d: number | null;
    range_position: number | null;
    outside: "below" | "above" | null;
  };
  spark: { day: string; send_out_7d_gwh_d: number | null }[];
  season?: StorageEntityDTO["season"];
}

export interface FundamentalsLngDTO {
  region: LngEntityDTO | null;
  countries: LngEntityDTO[];
  missing: { code: string; name: string; reason: string }[];
  simulated: boolean;
  unit: string;
  method: string;
}

export interface FundamentalsFlowsDTO {
  totals: FlowEntityDTO[];
  landings: FlowEntityDTO[];
  simulated: boolean;
  unit: string;
  method?: string;
  warnings: string[];
}

export interface FundamentalsStorageDTO {
  region: StorageEntityDTO | null;
  countries: StorageEntityDTO[];
  missing: { code: string; name: string; reason: string }[];
  reconciliation: {
    day: string;
    region_stock_twh: number;
    countries_stock_twh: number;
    countries_counted: number;
    countries_expected: number;
    difference_twh: number;
    complete: boolean;
  } | null;
  simulated: boolean;
  unit: string;
  method: string;
  warnings: string[];
}

/** One delivery day of the gas-for-power view for a bidding zone. */
export interface GasForPowerDayDTO {
  day: string;
  power_price: number | null;
  /** "day_ahead" (auction) or "market_index" (GB within-day reference). */
  power_price_basis?: string | null;
  residual_load_mw: number | null;
  implied_gas_burn_gwh: number | null;
  burn_basis: string[];
  gas_hub: string | null;
  gas_price: number | null;
  carbon_market: string | null;
  carbon_price: number | null;
  coal_price_per_mwh: number | null;
  clean_spark_spread: number | null;
  clean_dark_spread: number | null;
  fuel_switch_gas_price: number | null;
  currency: string;
}

export interface LngTerminalTermsDTO {
  terminal_id: string;
  name: string;
  country: string | null;
  hub: string;
  currency: string;
  regas_tariff_per_mwh: number;
  entry_tariff_per_mwh: number;
  fuel_retention_pct: number;
  port_costs_per_cargo: number;
  other_per_mwh: number;
  extra_sailing_days: number;
  source_note: string;
  capacity_basis?: "spot" | "long_term";
  variable_regas_per_mwh?: number | null;
  regime?: "regulated_indexed" | "regulated" | "auction" | "negotiated";
  fixed_per_cargo?: number;
  by_cargo_class?: Record<string, number> | null;
  source_url?: string | null;
  source_sha256?: string | null;
  effective_from?: string | null;
  retrieved_at_utc?: string | null;
  updated_by?: string;
  updated_at_utc?: string | null;
  provenance?: FigureProvenanceDTO;
}

export type LngTerminalTermsInput = Omit<
  LngTerminalTermsDTO,
  | "terminal_id"
  | "currency"
  | "updated_by"
  | "updated_at_utc"
  | "by_cargo_class"
  | "source_sha256"
  | "retrieved_at_utc"
  | "provenance"
> & { change_reason?: string };

/**
 * The shared dated cash valuation (`POST /api/research/cash-valuation`).
 *
 * One typed transport for the sandbox-only adaptation of
 * `domain/research/cash_valuation.py`. Every financial value - signed amounts, FX rates and
 * discount factors - is an **exact decimal string on the wire in both directions**. The client
 * never converts one to `number`, never parses one and never does cash arithmetic: a value that
 * went through a binary float (or through JavaScript's 53-bit integer range) could not be
 * re-stated exactly, which is the whole contract the route exists to keep. A repair of a value
 * beyond safe integer precision is exactly what this boundary must not do, so the fields are
 * `string` and the response is read, not recomputed.
 *
 * The business context entries are caller-supplied canonical `concept:value` strings. The
 * backend echoes them without resolving, looking up, inferring or entitling them
 * (`meta.references_verified` is always `false`), which is why the DTOs carry no entity types:
 * nothing here is a resolved entity reference.
 *
 * `decision_context` is deliberately absent from the request DTO. The sandbox gate reads the
 * raw JSON body and refuses a `RUNTIME_DECISION` claim before validation; this request model
 * forbids even a `SANDBOX_SCENARIO` claim as an unknown field,
 * so the only way to honour "SANDBOX_SCENARIO, never runtime-decision" is to send no context
 * claim at all - the route itself is the sandbox, and the response states the context.
 */
import type { CASH_VALUATION_LEG_CATEGORIES } from "../client";

/** The cash-flow leg vocabulary `CashFlowLegCategory` declares. */
export type CashValuationLegCategoryDTO = (typeof CASH_VALUATION_LEG_CATEGORIES)[number];

/** One valued leg as the engine serialized it: Decimals are exact strings, dates are ISO dates. */
export interface CashValuationLegValuationDTO {
  leg_id: string;
  category: CashValuationLegCategoryDTO;
  payment_date: string;
  currency: string;
  signed_amount: string;
  cash_amount_reporting_ccy: string;
  present_value_reporting_ccy: string;
  discount_factor: string;
  discount_curve_reference: string;
  discount_source_reference: string;
  discount_as_of: string;
  source_reference: string;
  fx_rate_reporting_per_leg: string;
  fx_source_reference: string;
  fx_as_of: string | null;
  description: string;
}

export interface LngEconomicsOnlyEnergyStageDTO {
  stage_id: string;
  /** `cargo_transfer`, `shipping`, `storage`, `regasification` or `other`. */
  kind: string;
  input_energy_mwh: string;
  output_energy_mwh: string;
  consumed_energy_mwh: string;
  physical_loss_energy_mwh: string;
  source_references: string[];
}

/** The exact ordered energy balance the backend composed from the declared stages. */
export interface LngEconomicsEnergyBalanceDTO {
  model_version: string;
  purchased_energy_mwh: string;
  delivered_energy_mwh: string;
  energy_basis_reference: string;
  energy_unit: string;
  total_consumed_energy_mwh: string;
  physical_loss_energy_mwh: string;
  total_reduction_energy_mwh: string;
  stage_count: number;
  stages: LngEconomicsOnlyEnergyStageDTO[];
  warnings: string[];
  source_references: string[];
  research_only: boolean;
  human_review_required: boolean;
}

/** The embedded shared cash valuation, with every Decimal serialized as an exact string. */
export interface LngEconomicsCashValuationDTO {
  model_version: string;
  contract_id: string;
  cargo_id: string;
  terminal_id: string;
  resource_id: string;
  valuation_date: string;
  reporting_currency: string;
  leg_valuations: CashValuationLegValuationDTO[];
  total_undiscounted_cash_reporting_ccy: string;
  net_present_value_reporting_ccy: string;
  assumptions: string[];
  warnings: string[];
  source_references: string[];
  lineage: string[];
  research_only: boolean;
  human_review_required: boolean;
}

/** One economics-only result as the route serialized it. */
export interface LngEconomicsOnlyResultDTO {
  research_only: boolean;
  human_review_required: boolean;
  model_version: string;
  action: string;
  contract_id: string;
  cargo_id: string;
  terminal_id: string;
  resource_id: string;
  valuation_date: string;
  reporting_currency: string;
  energy_basis_reference: string;
  energy_unit: string;
  purchased_energy_mwh: string;
  delivered_energy_mwh: string;
  total_consumed_energy_mwh: string;
  physical_loss_energy_mwh: string;
  total_reduction_energy_mwh: string;
  purchase_basis: string;
  purchase_included_cost_items: string[];
  cost_scope_statement: string;
  purchase_unit_price_eur_per_mwh: string;
  sale_unit_price_eur_per_mwh: string;
  unit_netback_eur_per_purchased_mwh: string;
  sale_basis_eur_per_delivered_mwh: string;
  purchase_outlay_eur: string;
  sale_proceeds_eur: string;
  total_downstream_costs_eur: string;
  cargo_margin_eur: string;
  margin_reconciliation_gap_eur: string;
  margin_reconciliation_tolerance_eur: string;
  net_present_value_eur: string;
  total_undiscounted_cash_eur: string;
  cash_valuation: LngEconomicsCashValuationDTO;
  energy_balance: LngEconomicsEnergyBalanceDTO;
  physical_readiness: string;
  readiness_assessed: boolean;
  assumptions: string[];
  warnings: string[];
  source_references: string[];
  lineage: string[];
}

/**
 * The sandbox envelope of the LNG economics-only route.
 *
 * Caller-supplied and unverified, no customer approval, no physical readiness assessment and
 * `SANDBOX_SCENARIO` as the only decision context this route can carry. A profitable result is
 * never delivery feasibility, terminal/slot/storage rights or nomination authority.
 */
export interface LngEconomicsOnlyMetaDTO extends ApiMeta {
  decision_context: "SANDBOX_SCENARIO";
  caller_supplied: true;
  references_verified: false;
  physical_readiness: string;
  readiness_assessed: boolean;
  customer_approval: false;
  source_references: string[];
  warnings: string[];
}

/** One operator of the public LNG terminal tariff register and whether the firm may read its documents (CP-11). */
export interface LngTariffOperatorDTO {
  operator: string;
  display_name: string;
  legal_url: string;
  finding: string;
  checked_on: string;
  permission_state: "needs_firm_terms" | "permitted";
  reference: string | null; permission_dated_on: string | null;
  recorded_by: string | null;
  recorded_at_utc: string | null;
}

/** One published figure in the register: a candidate until a second person reviews it. */
export interface LngTerminalTariffDTO {
  tariff_id: string;
  terminal_id: string;
  operator: string;
  terminal_name: string;
  product: string;
  charge_basis: string;
  amount: number | null;
  currency: string;
  unit: string | null;
  by_cargo_class: Record<string, number> | null;
  valid_from: string | null;
  valid_to: string | null;
  period_label: string | null;
  excludes: string[];
  source_url: string | null;
  document_title: string | null;
  retrieved_at_utc: string;
  review_status: "CANDIDATE" | "REVIEWED";
  recorded_by: string | null;
  reviewed_by: string | null;
  reviewed_at_utc: string | null;
}

export interface LngTerminalTariffRegisterDTO {
  operators: LngTariffOperatorDTO[];
  tariffs: LngTerminalTariffDTO[];
  counts: { reviewed: number; candidate: number; terminals: number };
}

/** One of the firm's assumption sets, without its values (`GET /api/assumption-sets`). */
export interface AssumptionSetSummaryDTO {
  set_id: string;
  name: string;
  scope: "organisation" | "book";
  book_id: string | null;
  approved_version: number | null;
}

export interface CargoLegDTO {
  key: string;
  label: string;
  amount: number | null;
  unit: string;
  input_class: string;
  source: string;
}

export interface CargoTerminalDTO {
  terminal_id: string;
  name: string;
  hub: string;
  currency: string;
  arrival_month: string;
  reason: string | null;
  cost_per_mwh: number | null;
  netback_per_mwh: number | null;
  margin_per_mwh: number | null;
  /** The margin in the reporting currency per MWh, when terminals in several currencies rank together. */
  margin_reporting_per_mwh?: number | null;
  margin_usd_mmbtu: number | null;
  margin_total: number | null;
  lifting_margin_per_mwh: number | null;
  margin_low_per_mwh: number | null;
  margin_high_per_mwh: number | null;
  regas_basis: string;
  grade: string;
  assumptions: number;
  excludes: string[];
  legs: CargoLegDTO[];
  /** USD per one unit of the hub currency used on this row, and where it came from. */
  fx_usd_per_unit?: number | null;
  fx_source?: string;
  /** The margin step by step, hub currency per MWh delivered (hub, gas in kind, entry, regas,
   * netback, FOB or DES, boil-off, freight, margin). */
  steps?: { key: string; amount: number | null; kind: "total" | "delta" }[];
  /** Henry Hub versus the hub (design C.4), FOB rows only: the delivered and netback views. */
  delivered_spread?: CargoDeliveredSpreadDTO | null;
  /** Every item, hub currency per MWh delivered and per cargo, with source, as-of and version. */
  cost_stack?: CargoCostStackDTO | null;
  /** Best, or how far behind the best and the item that explains most of it. */
  why?: CargoWhyDTO | null;
  /** When the hub price was read, and whether it is simulated (a forward needs a licence). */
  hub_as_of?: string | null;
  hub_licence_needed?: boolean;
  /** Items not held and so left out of this row's netback (entry, gas_in_kind). */
  excluded?: string[];
  /** Terms the demo desk seeded: fictional. */
  demo?: boolean;
  /** What the published reference says of the terminal (operator, regime, why no price). */
  published?: {
    operator: string;
    country: string;
    regime: string;
    entry_tso: string;
    entry_point: string;
    not_published: string;
    permission_operator: string | null;
  } | null;
}

/** One published tariff figure as used: period, status, dates, source and terms. */
export interface CargoTariffVersionDTO {
  charge_id: string;
  period: string;
  valid_from: string | null;
  valid_to: string | null;
  status: "FINAL" | "INDICATIVE";
  published_on: string | null;
  read_on: string;
  source_title: string;
  source_url: string;
  terms: string;
  published_unit: string;
  published_value: number;
  carried_forward: boolean;
  note: string;
}

export interface CargoStackItemDTO {
  key: string;
  per_mwh: number | null;
  total: number | null;
  input_class: string;
  source: string;
  as_of?: string | null;
  licence_needed?: boolean;
  rate?: number | null;
  basis?: string;
  versions?: CargoTariffVersionDTO[] | null;
  excluded?: boolean;
  tonnes?: number | null;
  usd?: number | null;
  usd_mmbtu?: number | null;
  mmbtu?: number | null;
  des_currency?: string;
  des_per_mwh?: number | null;
}

export interface CargoCostStackDTO {
  currency: string;
  q_del_mwh: number | null;
  value: CargoStackItemDTO[];
  cost: CargoStackItemDTO[];
  fx: { pair: string; usd_per_unit?: number | null; rate?: number | null; source: string; input_class: string } | null;
  net: CargoStackItemDTO;
  excluded: string[];
}

export type CargoWhyDTO =
  | { kind: "best"; excluded: string[] }
  | { kind: "behind"; behind_per_mwh: number | null; driver: string | null; driver_per_mwh: number | null; excluded: string[] };

export interface CargoVerdictDTO {
  state: "positive" | "all_negative" | "none_priced";
  blocked?: string | null;
  best_terminal_id?: string;
  best_name?: string;
  margin_per_mwh?: number | null;
  margin_total?: number | null;
  currency?: string;
  runner_up_id?: string | null;
  runner_up_name?: string | null;
  lead_per_mwh?: number | null;
  no_winner?: boolean;
  breakeven?: { basis: "des" | "fob"; value: number | null; unit: string };
  priced?: number;
  partial?: { terminal_id: string; name: string; excluded: string[] }[];
  left_out: { terminal_id: string; name: string; reason: string | null }[];
}

export interface CargoDesUnitDTO {
  mode?: "fixed" | "index";
  benchmark?: string;
  benchmark_price?: number | null;
  benchmark_currency?: string;
  slope?: number;
  premium?: number;
  entered: number;
  unit: "per_mwh" | "per_mmbtu" | "p_th";
  currency: string;
  per_mwh: number | null;
  factor: string;
}

export interface CargoUnitsDTO {
  mmbtu_per_mwh: number;
  mwh_per_mmbtu: number;
  therm_per_mmbtu: number;
  loaded: { mmbtu: number | null; mwh: number | null; therm: number | null } | null;
  delivered: { mmbtu: number | null; mwh: number | null; therm: number | null } | null;
  des: CargoDesUnitDTO | null;
}

export interface CargoSensitivitySideDTO {
  margin_change_per_mwh: number | null;
  best_terminal_id: string | null;
  flips: boolean;
}

export interface CargoDeliveredSpreadDTO {
  delivered_per_mwh: number | null;
  hub_per_mwh: number | null;
  arb_per_mwh: number | null;
  arb_total: number | null;
  sent_out_mwh: number | null;
  fob_netback_usd_mmbtu: number | null;
  fob_price_usd_mmbtu: number | null;
  lifting_price_usd_mmbtu: number | null;
  netback_margin_usd_mmbtu: number | null;
  netback_lifting_margin_usd_mmbtu: number | null;
  netback_total: number | null;
}

/** How a cargo's voyage was stated: a saved route, or the desk's own distance or days. */
export interface CargoVoyageDTO {
  basis: "saved_route" | "entered_distance" | "entered_days" | "standard" | "none";
  route_id: string | null;
  label?: string;
  source?: string;
  distance_nm?: number | null;
  speed_kn?: number | null;
  ballast?: "round" | "one_way";
}

export interface CargoResultDTO {
  cargo_id: string;
  label: string;
  term: "FOB" | "DES";
  blocked: string | null;
  q_load_mmbtu: number | null;
  q_del_mmbtu: number | null;
  q_del_mwh: number | null;
  fob_price_usd_mmbtu: number | null;
  lifting_price_usd_mmbtu: number | null;
  cost_usd_mmbtu: number | null;
  lifting_cost_usd_mmbtu: number | null;
  freight_usd: number | null;
  days: { laden: number; ballast: number; port: number } | null;
  legs: CargoLegDTO[];
  terminals: CargoTerminalDTO[];
  best_terminal_id: string | null;
  no_winner: boolean;
  grade: string;
  assumptions: number;
  voyage?: CargoVoyageDTO | null;
  /** Margin change per MWh for one input moved on its own, down and up; the old one-sided
   * figure is the upward move. A flip is a change of best terminal. */
  sensitivity?: {
    key: "hh" | "hire" | "hub" | "fx" | "boil_off" | "des" | "eua";
    bump: number;
    unit: string;
    margin_change_per_mwh: number;
    down?: CargoSensitivitySideDTO;
    up?: CargoSensitivitySideDTO;
    currency?: string;
  }[];
  verdict?: CargoVerdictDTO;
  units?: CargoUnitsDTO;
  eua?: { eur_t: number; input_class: string; source: string } | null;
}

/** A cargo to price; omitted figures come from the firm's approved assumption set. */
export interface CargoInput {
  cargo_id: string;
  label?: string;
  term: "FOB" | "DES";
  pricing_month?: string;
  q_load_mmbtu?: number;
  hh?: number;
  slope?: number;
  fee?: number;
  fob_price?: number;
  des_price?: number;
  des_pricing_mode?: "fixed" | "index";
  des_benchmark?: string;
  des_premium?: number;
  des_slope?: number;
  des_currency?: "EUR" | "GBP" | "USD";
  /** The unit the DES price is in: per MWh, per MMBtu, or pence per therm (GBP). */
  des_price_unit?: "per_mwh" | "per_mmbtu" | "p_th";
  /** DES: discharge port costs for the buyer's account, per call, in the DES currency. */
  discharge_port_cost?: number;
  route_id?: string;
  /** Fill what neither the request nor the assumption set holds with the desk standard (labelled). */
  standard?: boolean;
  /** The voyage as the desk states it when no saved route is named. */
  distance_nm?: number;
  laden_days?: number;
  ballast?: "round" | "one_way";
  speed_kn?: number;
  hire_per_day?: number;
  boil_off_pct_per_day?: number;
  ballast_fuel_mmbtu_per_day?: number;
  port_cost?: number;
  canal_cost?: number;
  insurance_pct?: number;
  exchange_clearing_fee_per_mwh?: number;
  hedge_slippage_per_mwh?: number;
  financing_rate_pct?: number;
  working_capital_days?: number;
}

export interface CargoHedgeLegDTO {
  hub: string;
  /** Delivery month, YYYY-MM. */
  month: string;
  /** Signed MWh: a short hedge is negative. */
  mwh: number;
  reference?: string | null;
}

export interface CargoPlanMonthDTO {
  hub: string;
  month: string;
  physical_mwh: number;
  hedge_mwh: number;
  net_mwh: number;
  cover_ratio: number | null;
  last_trading_day: string;
  trading: boolean;
}

export interface CargoPlanSuggestionDTO {
  kind: "roll" | "sell" | "buy_back" | "short_notice" | "find_slot" | "demurrage" | "deadline";
  text: string;
  hub: string | null;
  from_month: string | null;
  to_month: string | null;
  mwh: number | null;
  due_utc: string | null;
}

export interface CargoPlanBodyDTO {
  cargo_id: string;
  slot_status: "on_time" | "waiting" | "missed" | "no_slot";
  berth_utc: string | null;
  wait_hours: number;
  days_to_berth: number;
  boil_off_mwh: number;
  gas_in_kind_mwh: number;
  delivered_mwh: number;
  /** Loaded less boil-off up to the ETA (what stays aboard with no berth). */
  energy_at_eta_mwh?: number;
  send_out: { gas_day: string; mwh: number }[];
  send_out_end_utc?: string | null;
  months: CargoPlanMonthDTO[];
  demurrage_hours: number;
  demurrage_cost: number | null;
  suggestions: CargoPlanSuggestionDTO[];
}

export interface CargoPlanMonthShiftDTO {
  hub: string;
  month: string;
  physical_before_mwh: number;
  physical_after_mwh: number;
  change_mwh: number;
}

export interface CargoPlanChangeDTO {
  headline: string;
  slot_status_before?: CargoPlanBodyDTO["slot_status"];
  slot_status_after?: CargoPlanBodyDTO["slot_status"];
  boil_off_change_mwh: number;
  delivered_change_mwh: number;
  months?: CargoPlanMonthShiftDTO[];
  before: CargoPlanBodyDTO;
  /** Present on a what-if; the stored plan's own `last_change` leaves it out (it is `plan`). */
  after?: CargoPlanBodyDTO;
  [key: string]: unknown;
}

/** LNG-3 objectives of one option, all in EUR or MWh. */
export interface DisruptionObjectivesDTO {
  pnl_expected: number;
  pnl_worst: number;
  cost: number;
  flexibility_mwh: number;
  disrupted_mwh: number;
  [key: string]: number;
}

export interface DisruptionLegDTO {
  supply_id: string;
  label: string;
  kind: "lng" | "pipeline";
  terminal: string | null;
  hub: string | null;
  slot_id: string | null;
  moved: boolean;
  arrival: string | null;
  berth: string | null;
  wait_hours: number;
  send_out_first: string | null;
  send_out_last: string | null;
  send_out_mwh: number;
  borrowed: { gas_day: string; mwh: number }[];
  returned: { gas_day: string; mwh: number } | null;
  covered: { gas_day: string; mwh: number }[];
  usage: Record<string, number>;
  fees_eur: Record<string, number>;
  demurrage_eur: number;
  boil_off_mwh: number;
  /** The terminal's berth rule as applied (2026-11-26): whether the ship came within its arrival window. */
  on_time?: boolean | null;
  /** `in_turn`, `next_free_gap` (late: no priority) or `swap` (a berth-turn swap). */
  berth_priority?: string | null;
  held_by?: string | null;
  /** `berthing` (a late ship) or `arrival`: when laytime starts. */
  laytime_from?: string | null;
  laytime_wait_hours?: number;
  /** The own cargo whose berth turn the leg takes, when it swaps turns. */
  berth_swap?: string | null;
  berth_rule?: DisruptionBerthRuleDTO | null;
}

/** A terminal's berth access rule (2026-11-26): recorded with its citation, or the default. */
export interface DisruptionBerthRuleDTO {
  terminal: string;
  arrival_window_days: number;
  late_laytime_from: "berthing" | "arrival" | string;
  swap_needs_terminal_approval: boolean;
  /** `default` (none recorded), `terminal_code`, `example` or `assumption`. */
  basis: "default" | "terminal_code" | "example" | "assumption" | string;
  citation: string | null;
  text: string | null;
  rule: string;
}

/** The negotiated quote an option taking another company's berth turn needs (never its demurrage). */
export interface DisruptionQuoteDTO {
  call_id: string;
  label: string;
  counterparty: string;
  terminal: string;
  berth: string;
  status: "pending" | "entered";
  /** EUR; null while the quote is still to obtain (the option is then not ranked as costed). */
  amount_eur: number | null;
  text: string;
  source: string | null;
  note: string | null;
}

/** An approval the option needs from a terminal operator, as data and in an English sentence. */
export interface DisruptionApprovalRequestDTO {
  /** `berth_order` (a change of berth turn) or `ship_substitution` (another ship of the book in the slot). */
  kind: "berth_order" | "ship_substitution" | string;
  terminal: string;
  /** The other cargo's or call's label. */
  with: string;
  /** The other company, null for a cargo of the book. */
  party: string | null;
  text: string;
}

/** What an option does to another company's call: stated, never valued in the book's P&L. */
export interface DisruptionCounterpartyEffectDTO {
  kind: "berth_delay" | string;
  owner: "third_party";
  call_id: string;
  label: string;
  counterparty: string;
  terminal: string;
  delay_days: number;
  held_by: string | null;
  swapped: boolean;
  in_pnl: false;
  value_eur: null;
  text: string;
  sources: string[];
}

/** LNG-4: how a figure in another currency is converted (ECB by default; omitted keys keep the default). */
export interface DisruptionFxQuery {
  reporting_currency?: "EUR" | "GBP" | "USD";
  fx_source?: "ECB" | "WMR" | "BFIX" | "manual";
  fx_fixing?: string;
  fx_rate_date?: string;
  /** With `fx_source` manual: units of `fx_currency` per 1 EUR. */
  fx_rate?: number;
  fx_currency?: "USD" | "GBP";
  eta_utc?: string;
  berth_delay_hours?: number;
}

/** LNG-4: one conversion as `_fx_rate` answered it. */
export interface FxResolutionDTO {
  from: string;
  to: string;
  rate: number | null;
  source: string | null;
  label: string | null;
  rate_date: string | null;
  tried: string[];
  simulated: boolean;
  entered_by_hand: boolean;
  missing: string | null;
}

/** LNG-4: the FX choice a read used. */
export interface DisruptionFxDTO {
  choice: { source: string; fixing: string | null; rate_date: string | null; rate: number | null; rate_currency: string | null; reporting_currency: string; default: boolean };
  rate_date_used: string;
  sources: string[];
  conversion: string;
}

/** LNG-4: demurrage as the contract states it, and as converted. */
export interface DisruptionDemurrageDTO {
  rate_per_day: number | null;
  currency: string | null;
  source: string | null;
  terms: string | null;
  laytime_hours: number | null;
  laytime_source: string | null;
  eur_per_day: number | null;
  fx: FxResolutionDTO | null;
  note: string;
  warning: string | null;
}

/** LNG-4: a firm delivery an option breaks. */
export interface DisruptionBreachDTO {
  obligation_id: string;
  contract_id: string | null;
  counterparty: string;
  point: string;
  text: string;
  shortfall_mwh: number;
  days: { gas_day: string; mwh: number }[];
  penalty_eur_mwh: number | null;
  penalty_held: boolean;
  penalty_terms: string | null;
  exposure_eur: number | null;
}

/** LNG-4: a cargo or supply running to plan that an option moves. */
export interface DisruptionDisruptsDTO {
  supply_id: string;
  label: string;
  mwh: number;
  from?: string | null;
  to?: string | null;
  cause?: string;
  [key: string]: unknown;
}

/** LNG-4: one opportunity cost of an option: a call delayed, capacity or storage forgone. */
export interface DisruptionOpportunityDTO {
  kind: "berth_delay" | "capacity_forgone" | "storage_forgone" | string;
  text: string;
  value_eur: number;
  sources: string[];
  owner?: "own" | "third_party";
  label?: string;
  [key: string]: unknown;
}

/** LNG-4: substitute supply an option buys to cover a short obligation. */
export interface DisruptionCoverDTO {
  source_id: string;
  obligation_id: string;
  mwh: number;
  days: { gas_day: string; mwh: number }[];
  [key: string]: unknown;
}

/** LNG-4: one arithmetic line with the price, rate and tariff sources it applied. */
export interface DisruptionLineDTO {
  label: string;
  value: number;
  text: string;
  sources: string[];
  basis: "direct" | "opportunity";
}

/** LNG-4: an option of the recommended set and why. */
export interface DisruptionRecommendedDTO {
  option_id: string;
  key: string;
  title: string;
  basis: "clean" | "best_expected" | "overall" | string;
  reason: string;
}

export interface DisruptionOptionDTO {
  option_id: string;
  key: string;
  kind: string;
  title: string;
  feasible: boolean;
  /** LNG-4: whether the option can physically happen (the only refusal on choose). */
  possible?: boolean;
  /** LNG-4: position in the list (1 first), by the ordering weights. */
  rank?: number | null;
  flags?: {
    physically_possible: boolean;
    contract_breach: boolean;
    disrupts_normal_cargo: boolean;
    /** A berth-turn swap: the terminal has to accept the change of berth order. */
    needs_terminal_approval?: boolean;
    /** A swap with another company's slot whose quote is still to obtain. */
    counterparty_quote_pending?: boolean;
  };
  breaches?: DisruptionBreachDTO[];
  disrupts?: DisruptionDisruptsDTO[];
  recommended_as?: string[];
  recommended_why?: string[];
  covers?: DisruptionCoverDTO[];
  direct_pnl_expected?: number;
  opportunity_cost_expected?: number;
  opportunity?: DisruptionOpportunityDTO[];
  /** 2026-11-26: the other company's quote a swap with its berth turn needs. */
  quotes?: DisruptionQuoteDTO[];
  /** 2026-11-26: the approvals the option needs (the terminal, for a change of berth order). */
  approvals?: string[];
  /** The same approvals as data (one per sentence), for the client to word in the reader's language. */
  approval_requests?: DisruptionApprovalRequestDTO[];
  /** 2026-11-26: other companies' calls the option delays; stated, not in the P&L. */
  counterparty_effects?: DisruptionCounterpartyEffectDTO[];
  reporting?: {
    currency: string;
    fx?: FxResolutionDTO | null;
    figures?: Record<string, number> | null;
    values?: Record<string, number> | null;
    warning?: string;
  } | null;
  reasons: string[];
  notes: string[];
  on_frontier: boolean;
  dominated_by: string | null;
  dominated_why: string[];
  objectives: DisruptionObjectivesDTO;
  score: number;
  affects_other_supplies: string[];
  interruptible_mwh: number;
  releases: string[];
  swaps: string[][];
  obligations: unknown[];
  scenarios: { scenario_id: string; label: string; pnl: number; direct_pnl?: number; opportunity_cost?: number }[];
  hedge_legs: unknown[];
  legs: DisruptionLegDTO[];
}

export interface DisruptionOptionDetailDTO extends DisruptionOptionDTO {
  cargo_id: string;
  book_id: string;
  recommended: boolean;
  recommended_option_id: string | null;
  dominated_by_title: string | null;
  components?: Record<string, number>;
  arithmetic?: DisruptionLineDTO[];
  scenario_detail?: { scenario_id: string; label: string; pnl: number; components: Record<string, number>; arithmetic: DisruptionLineDTO[] }[];
  recommended_set?: DisruptionRecommendedDTO[];
  fx?: DisruptionFxDTO;
  mandates: { checked: number; moves: unknown[]; error?: string };
  advisory: string;
}

export interface DisruptionRunDTO {
  run_id: string;
  computed_at_utc: string;
  trigger: string;
  change: "recommendation" | "frontier" | "pnl" | null;
  notified: boolean;
  recommended_option_id: string | null;
  recommended_title: string | null;
  recommended_pnl_eur: number | null;
  frontier: string[];
  disrupted: unknown[];
}

export interface DisruptionDecisionDTO {
  decision_id: string;
  cargo_id: string;
  book_id: string;
  run_id: string | null;
  option_id: string;
  option_key: string;
  title: string;
  recommended_option_id: string | null;
  was_recommended: boolean;
  objectives: DisruptionObjectivesDTO;
  note: string | null;
  decided_by: string;
  decided_at_utc: string;
  /** Always false: a choice is a record; nothing is booked, traded, nominated or sent. */
  booked: false;
  /** LNG-4: the recommended set when chosen, what the choice breaks and moves, and the FX choice. */
  recommended_set?: DisruptionRecommendedDTO[];
  consequences?: { flags: DisruptionOptionDTO["flags"]; breaches: DisruptionBreachDTO[]; disrupts: DisruptionDisruptsDTO[]; opportunity: DisruptionOpportunityDTO[]; covers: DisruptionCoverDTO[]; rank: number | null; recommended_as: string[] } | null;
  fx?: DisruptionFxDTO | null;
}

export interface DisruptionResultDTO {
  disrupted: { supply_id: string; label: string; kind: string; arrival: string | null; slot_id: string | null; terminal: string | null; eta_confidence?: string | null; curtailed: { gas_day: string; mwh: number }[] }[];
  scenarios: { scenario_id: string; label: string; eta_shift_days: number; price_factor: number }[];
  objectives: { name: string; sense: "max" | "min" }[];
  options: DisruptionOptionDTO[];
  frontier: string[];
  recommended: string | null;
  /** LNG-4: the options recommended, each named once, with the basis and a reason. */
  recommended_set?: DisruptionRecommendedDTO[];
  /** LNG-4: how the P&L splits into direct and opportunity cost. */
  valuation?: string;
  fx?: DisruptionFxDTO;
  pipeline_outages?: PipelineOutageSupplyDTO[];
  digest: string;
  preference: { risk_weight: number; disruption_eur_per_mwh: number; disruption_eur_per_supply: number; flexibility_eur_per_mwh: number; rule: string; sources: Record<string, string> };
  costs: Record<string, number>;
  inputs: { input: string; source: string }[];
  /** 2026-11-26: each terminal's berth rule as applied (recorded and cited, or the default). */
  berth_rules?: DisruptionBerthRuleDTO[];
  warnings: string[];
  /** The warnings as declared notes (`domain/ontology/notes.py`), when the server sends them. */
  notes?: ServerNote[];
  timeline: DisruptionRunDTO[];
  advisory: string;
}

export interface DisruptionOptionsDTO extends DisruptionResultDTO {
  cargo: { cargo_id: string; vessel_name: string | null; book_id: string; eta_utc: string | null; arrival_gas_day: string | null; energy_mwh: number | null; simulated: boolean; [key: string]: unknown };
  status: "disrupted" | "affected" | "as_planned";
  book_options: number;
  decision: DisruptionDecisionDTO | null;
  /** LNG-4: the cargo's demurrage as its contract states it, and as converted. */
  demurrage?: DisruptionDemurrageDTO | null;
  as_of_utc?: string;
  what_if?: {
    eta_utc: string;
    berth_delay_hours: number;
    effective_eta_utc: string;
    effective_arrival_gas_day: string;
    stored: boolean;
  } | null;
}

export interface DisruptionFrontierDTO extends DisruptionResultDTO {
  book_id: string;
  supplies: { supply_id: string; label: string; kind: string; terminal: string | null; slot_id: string | null; arrival: string | null }[];
  obligations: { obligation_id: string; counterparty: string; point: string; first_gas_day: string; last_gas_day: string; mwh_per_day: number; firm: boolean }[];
  what_if: boolean;
}

/** The slot a cargo is aimed at, as the plan used it. */
export interface CargoSlotDTO {
  slot_id: string;
  terminal: string;
  window_start_utc: string;
  window_end_utc: string;
  send_out_mwh_per_day: number;
}

/** When the cargo's plan inputs last changed, what changed and who changed it (additive). */
export interface CargoChangeMetaDTO {
  at_utc: string;
  /** `eta`, `departure`, `energy`, `slot`, `hedges`, `status`, `destination`; `recorded` first. */
  kinds: string[];
  /** The person who recorded a hedge set, else `import <source_system>`. */
  by: string;
  eta_before_utc: string | null;
}

/** What an LNG cargo's ETA rests on (LNG-2, lesson P3); null fields: the source did not say. */
export interface CargoEtaDTO {
  basis: "master_notice" | "ais_declared" | "feed_estimate" | "schedule" | "manual" | null;
  confidence: "high" | "medium" | "low" | null;
  /** The source system that last set the ETA. */
  source: string;
  recorded_at_utc: string | null;
  /** The same in English words, as the server's messages put it. */
  text: string;
}

/** Who a cargo change is for (LNG-2). */
export type CargoRole = "trader" | "scheduler" | "risk" | "desk_head";

/** A cargo change's message for one role, open or withdrawn (LNG-2; `GET .../plan` roles). */
export interface CargoRoleMessageDTO {
  alert_id: string;
  cargo_id: string;
  role: CargoRole;
  category: string;
  /** The job functions the message is for. */
  for: string[];
  status: "open" | "acknowledged" | "withdrawn" | string;
  severity: "info" | "warning" | "critical";
  title: string;
  title_zh: string | null;
  lines: string[];
  lines_zh: string[];
  items: Record<string, unknown>[];
  due_utc: string | null;
  inputs_as_of: {
    eta: CargoEtaDTO;
    revision: number;
    event_at_utc: string | null;
    rebuilt_at_utc: string;
    line: string;
  } | null;
  withdrawn: { reason: string; reason_zh?: string; at_utc: string; revision: number } | null;
  notified_at_utc: string | null;
  updated_at_utc: string;
  simulated: boolean;
  /** True when the message is for one of the reader's job functions. */
  mine: boolean;
}

/** The board's short form of an open role message (LNG-2; additive). */
export interface CargoAttentionDTO {
  alert_id: string;
  role: CargoRole;
  severity: "info" | "warning" | "critical";
  title: string;
  title_zh: string | null;
  due_utc: string | null;
  mine: boolean;
  updated_at_utc: string;
}

/** The board's and the plan's cargo line (`_summary` on the server). */
export interface CargoSummaryDTO {
  cargo_id: string;
  vessel_name?: string | null;
  vessel_imo?: string | null;
  status?: string;
  book_id?: string | null;
  load_port?: string | null;
  destination_terminal?: string | null;
  departed_at_utc?: string | null;
  eta_utc?: string | null;
  source_system?: string;
  imported_at_utc?: string | null;
  simulated?: boolean;
  slot_status?: CargoPlanBodyDTO["slot_status"];
  hub?: string | null;
  slot?: CargoSlotDTO | null;
  /** The cargo record's loaded energy (MWh). */
  loaded_mwh?: number | null;
  delivered_mwh?: number;
  suggestions?: number;
  changed?: CargoChangeMetaDTO | null;
  /** What the ETA rests on (additive). */
  eta?: CargoEtaDTO;
}

export interface CargoHedgeLegHeldDTO extends CargoHedgeLegDTO {
  created_by: string;
  created_at_utc: string;
}

export interface CargoSlotOptionDTO {
  slot_id: string;
  terminal: string;
  window_start_utc: string;
  window_end_utc: string;
  send_out_gwh_d: number | null;
  held_by: string | null;
  /** False when another cargo holds the slot. */
  free: boolean;
}

export interface CargoPlanDTO {
  cargo: CargoSummaryDTO & Record<string, unknown>;
  inputs: { input: string; value?: unknown; source: string }[];
  plan: CargoPlanBodyDTO;
  contract: (Record<string, unknown> & {
    contract_id?: string;
    warning?: string | null;
    mspa?: { master_contract_id: string; laytime_hours: number | null; demurrage_usd_per_day: number | null } | null;
  }) | null;
  voyage_terms?: {
    charter_reference?: string | null;
    laytime_hours?: number | null;
    demurrage_rate_per_day?: number | null;
    demurrage_currency?: string | null;
    demurrage_eur_per_day?: number | null;
    boil_off_pct_per_day?: number | null;
    source_reference?: string | null;
  } | null;
  last_change: CargoPlanChangeDTO | null;
  /** The hedge legs held against the cargo, with who recorded them (additive). */
  hedges?: CargoHedgeLegHeldDTO[];
  /** Slots a what-if may move the cargo to (additive). */
  slot_options?: CargoSlotOptionDTO[];
  /** Each role's message about the cargo's last change, open or withdrawn in the last day (additive). */
  roles?: CargoRoleMessageDTO[];
  as_of_utc: string;
  advisory: string;
}

export interface CargoPlanBoardLineDTO extends CargoSummaryDTO {
  /** What the last schedule or hedge change did; null before the second recorded state. */
  headline?: string | null;
  contract_warning?: string | null;
  /** The first suggestion's text, if any. */
  next?: string | null;
  /** The non-deadline suggestion due first (additive). */
  next_action?: CargoPlanSuggestionDTO | null;
  /** The next futures expiry that matters for the cargo (additive). */
  next_expiry?: CargoPlanSuggestionDTO | null;
  /** The plan's hub months (additive). */
  months?: CargoPlanMonthDTO[];
  /** The open role messages about the cargo, for the board's "who must act" (additive). */
  attention?: CargoAttentionDTO[];
  /** Set instead of the plan when the cargo's inputs cannot be planned (e.g. cargo_incomplete). */
  error?: string;
  [key: string]: unknown;
}

export interface CargoEconomicsDTO {
  arrival_month: string;
  fx_method: string;
  cargoes: CargoResultDTO[];
  table: {
    cargo_id: string;
    label: string;
    term: "FOB" | "DES";
    arrives: string;
    blocked: string | null;
    cost_per_mwh: number | null;
    best_terminal: string | null;
    netback_per_mwh: number | null;
    margin_per_mwh: number | null;
    lifting_margin_per_mwh: number | null;
    currency: string | null;
    no_winner: boolean;
    grade: string;
    assumptions: number;
  }[];
  terminals_considered: string[];
  reporting_currency?: string;
  /** The assumption-set version the evaluation read, or null when none is approved. */
  assumption_version?: string | null;
  /** Henry Hub against the hub, daily: the same chain on each day both prices are held. */
  delivered_spread_history?: {
    terminal_id: string;
    hub: string;
    currency: string;
    fx: string;
    hh_source: "EIA" | "demo" | null;
    hh_days: number;
    points: { day: string; hh: number; hub_per_mwh: number; delivered_per_mwh: number; arb_per_mwh: number; simulated: boolean }[];
  } | null;
  delivered_spread_series?: {
    terminal_id: string;
    cargo_id: string;
    points: {
      arrival_month: string;
      pricing_month: string;
      reason: string | null;
      hh: number | null;
      hh_class: string | null;
      hub_per_mwh: number | null;
      delivered_per_mwh: number | null;
      arb_per_mwh: number | null;
      grade: string;
    }[];
  } | null;
}

export interface SetupViewDTO {
  state: {
    status: "not_started" | "in_progress" | "completed" | "dismissed";
    current_step: string | null;
    steps_visited: string[];
    configured_by: "admin" | "demo_profile" | "environment" | null;
    updated_by: string | null;
    updated_at_utc: string | null;
  };
  show_on_sign_in: boolean;
  catalogue: {
    steps: { step: string; items: SetupItemDTO[] }[];
    excluded: { source_id: string; reason: string }[];
  };
  key_storage_ready: boolean;
  ai_external_enabled: boolean;
  /** LNG terminal tariffs the product holds (`lng_terminal_terms`) and where they came from. */
  terminal_tariffs: {
    held: number; from_operator: number; desk_entered: number;
    reviewed?: number; candidate?: number;
    /** Operators whose reuse permission the firm has not recorded (their documents are not read). */
    operators_needing_terms?: string[];
    terminals: string[]; latest_read_at_utc: string | null;
  };
}
