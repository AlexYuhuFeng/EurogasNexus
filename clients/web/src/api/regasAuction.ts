/**
 * Wire types of the regas auction desk (`/api/desk/regas-auctions...`): cases, the live answer,
 * snapshots, the read-only what-if. Money, prices and energy arrive as exact decimal text; the
 * screen formats them and never adds them up itself.
 */

export type RegasState =
  | "missing_inputs"
  | "illustration"
  | "no_level"
  | "room"
  | "at_limit"
  | "stop"
  /** The contract does not say what the bid is measured against: the trader is asked. */
  | "bid_limit_undefined"
  /** The measured party keeps its minimum whatever the slot costs: no bid limit. (When it keeps
   *  it at no slot price the state is "stop", with `limit_reason` "minimum_unreachable".) */
  | "bid_limit_unbound";
export type RegasCaseState = "open" | "won" | "lost" | "lapsed";

export interface RegasEntryDTO {
  value: string;
  by?: string;
  at?: string;
  link?: string | null;
}

export interface RegasCaseInputsDTO {
  schema: number;
  title: string;
  terminal: { terminal_id: string; name: string; hub: string; by_hand: boolean };
  slot: { first_day: string; last_day: string; quantity: string; unit: string; factor: string | null; factor_source: string | null; source?: string };
  auction: {
    format: string;
    opens_at: string | null;
    closes_at: string;
    time_zone: string;
    quotation: "per_mwh" | "per_slot";
    level: RegasEntryDTO | null;
    level_history: RegasEntryDTO[];
    notice_key: string | null;
    link: string | null;
  };
  owner: { counterparty_id: string | null; name: string; by_hand: boolean };
  offer: {
    kind: "fixed" | "formula" | "none";
    price?: string;
    price_unit?: string;
    index_hub?: string;
    pricing?: "send_out_days" | "month";
    pricing_month?: string;
    slope?: string;
    constant?: string;
    constant_unit?: "MWh" | "MMBtu";
    tolerance_pct: string;
    expires_at: string | null;
  };
  /** Send-out per day: weights, or MWh per day checked against the slot and the terminal. */
  profile: { weights: string[] | null; mwh?: string[] | null; limits?: { min_mwh_d?: RegasEntryDTO; max_mwh_d?: RegasEntryDTO } };
  /** The contract's terms as stored on the case (absent: a first-version case). */
  contract?: RegasContractTerms | null;
  arrival?: { planned_day?: string; tolerance_days?: number };
  fx_hedges?: { amount: string; rate: string; source: string; reference: string; by: string; at: string }[];
  delay_days: number;
  costs: Record<string, RegasEntryDTO>;
  /** Hand-entered hub prices, in the quotation stated in `unit` (the hub's own: USD/MMBtu for
   *  Henry Hub, GBp/th for NBP); a price stored before units were stated has none and is per MWh. */
  prices: Record<string, { all?: RegasEntryDTO; days?: Record<string, RegasEntryDTO>; unit?: string }>;
  fx: RegasEntryDTO | null;
  rate_pct: RegasEntryDTO | null;
}

export interface RegasCaseDTO {
  case_id: string;
  book_id: string;
  title: string;
  terminal_id: string;
  terminal_name: string;
  hub: string;
  counterparty_id: string | null;
  counterparty_name: string;
  state: RegasCaseState;
  auction_opens_at_utc: string | null;
  auction_closes_at_utc: string;
  offer_expires_at_utc: string | null;
  notice_key: string | null;
  inputs?: RegasCaseInputsDTO;
  version: number;
  created_by: string;
  created_at_utc: string;
  updated_by: string;
  updated_at_utc: string;
  closed_by: string | null;
  closed_at_utc: string | null;
  close_note: string | null;
  position_seam: Record<string, unknown> | null;
}

export interface RegasCostLineDTO {
  key: string;
  label: string;
  basis: string;
  value: string | null;
  input_class: string;
  source: string;
  origin: "register" | "publication" | "computed" | "hand" | "default" | "contract";
  entered_by: string | null;
  entered_at: string | null;
  link: string | null;
  held: boolean;
  total: string | null;
  per_mwh: string | null;
  /** Who carries the line under the contract: the desk, the cargo owner or both. */
  bearer?: "desk" | "owner" | "shared";
  desk_share_pct?: string;
  pass_through?: boolean;
  when?: "always" | "late" | "early";
  free_days?: number;
  applies?: boolean;
  /** Whether `value` was entered, or is what a computed line comes to per MWh. */
  value_is?: "entered" | "computed_per_mwh";
  /** What a computed financing line is computed from (rate, days tied, day count, on what). */
  computed_from?: { rate_pct: string | null; days_tied: string; day_count: string; on: string | null } | null;
}

/** A hand-entered price checked against the live price for the same day. */
export interface RegasHandPriceCheckDTO {
  key: string;
  hub: string;
  day: string;
  hand_per_mwh: string;
  live_per_mwh: string;
  live_source?: string;
  live_as_of_utc?: string | null;
  gap_per_mwh: string;
  gap_pct: string;
  far: boolean;
}

/**
 * A contract's terms as data: the server reads them, the screen only fills the figures the
 * contract leaves blank and sends them back. A figure is exact text, or a stamped entry.
 */
export type RegasContractFigure = string | number | { value: string; by?: string; at?: string; from?: string };
export type RegasContractTerms = { [key: string]: RegasContractFigure | boolean | null | RegasContractTerms | RegasContractTerms[] | string[] };

export interface RegasPartyAccountDTO {
  total: string;
  per_mwh: string;
  lines: { key: string; label: string; amount: string; kind: string; bearer?: string }[];
}

export interface RegasPartiesDTO {
  at: "max_bid" | "level" | "before_slot";
  slot_cost: string;
  remuneration: string;
  desk: RegasPartyAccountDTO;
  owner: RegasPartyAccountDTO;
}

export interface RegasContractAnswerDTO {
  contract: {
    name: string;
    /** A label the contract states (principal, agency or the desk's own word), never a branch. */
    role: string;
    description: string;
    template: { key: string; file: string } | null;
    carried_over: boolean;
    purchase: boolean;
    /** What the desk earns from the owner, when the contract pays it anything. */
    remuneration: { paid_by: "desk" | "owner"; fixed: { amount: string | null; basis: string; period_days: number | null; source: string }[]; share: { pct: string | null; of: string; above_per_mwh: string | null; include_slot: boolean } | null; floor: string | null; cap: string | null } | null;
    bid_limit: { measured_against: "desk" | "owner" | null; minimum: string | null; minimum_source: string; basis: string };
    notes: string[];
  };
  risks: { key: string; text: string }[];
  question: { key: string; text: string; options: { value: string; label: string }[] } | null;
  parties: RegasPartiesDTO[];
  /** What a day late or early does to the bid limit and to each party (per day, and by day). */
  timing: {
    planned_day: string;
    tolerance_days: number;
    delay_days: number;
    slot_cost: string | null;
    per_day_late: { max_bid: string | null; desk: string | null; owner: string | null };
    per_day_early: { max_bid: string | null; desk: string | null; owner: string | null };
    /** The slot's own send-out window; a late or early ship can move days outside it. */
    window?: { first_day: string; last_day: string };
    late_leaves_window?: boolean;
    early_leaves_window?: boolean;
    rows: { offset: number; computed: boolean; first_day: string | null; max_bid: string | null; desk: string | null; owner: string | null; outside_window_days?: number }[];
  } | null;
  /** The case's own arrival offset moving send-out days outside the slot's window, in words. */
  window_note?: string | null;
  /** Exchange exposure on the cargo payment: shown, never hedged by the tool. */
  fx: {
    currency: string;
    rate: string;
    rate_source: string;
    payment: string;
    payment_value: string;
    covered: string;
    open: string;
    open_value: string;
    per_one_pct: string;
    statement: string;
    auto_hedge: false;
    days: { day: string; amount: string; value: string; covered: string; open: string }[];
  } | null;
}

export interface RegasDayDTO {
  day: string;
  sent_out_mwh: string;
  price: string;
  revenue: string;
  native_value: string | null;
  native_unit: string | null;
  class: string | null;
  source: string | null;
  as_of_utc: string | null;
}

export interface RegasHedgeDTO {
  hub: string;
  month: string;
  side: "sell" | "buy";
  mwh: string;
  half_spread: string;
  half_spread_source: string;
  half_spread_class: string;
  cost: string;
  long_mwh: string;
  formula_mwh: string;
  covered_mwh: string;
  contract: string;
  desk_unit: string;
  desk_volume: string | null;
  instrument: string;
  last_trading_day: string;
  month_futures_stopped: boolean;
}

export interface RegasExposureDTO {
  hub: string;
  month: string;
  long_mwh: string;
  formula_mwh: string;
  covered_mwh: string;
  residual_mwh: string;
  per_unit_move: string;
}

export interface RegasReadDTO {
  key: string;
  value: string | null;
  class: string;
  source: string;
  as_of_utc: string | null;
  native_value: string | null;
  native_unit: string | null;
}

export interface RegasAnswerDTO {
  computed: boolean;
  state: RegasState;
  missing: string[];
  missing_labels: { key: string; kind: string; what: string }[];
  simulated: boolean;
  illustration: string | null;
  hand_entered: string[];
  defaults: string[];
  grade: string;
  currency: string;
  quotation: "per_mwh" | "per_slot";
  as_of_utc: string;
  max_bid_total?: string;
  max_bid_quoted?: string;
  max_bid_per_mwh?: string;
  /** The same figure as `max_bid_*` under its reference name: the slot price that leaves the desk
   *  its target margin (a reference for the trader's decision, never an instruction). */
  price_at_target_margin_total?: string | null;
  price_at_target_margin_quoted?: string | null;
  /** The slot price at which the desk nets zero; absent where the slot price does not move the
   *  desk (the cargo owner pays it). */
  break_even_slot_total?: string | null;
  break_even_slot_quoted?: string | null;
  quoted_low?: string | null;
  quoted_high?: string | null;
  level?: string | null;
  headroom?: string | null;
  energy_unloaded_mwh?: string;
  energy_sent_out_mwh?: string;
  revenue?: string;
  gross?: string;
  average_hub_price?: string;
  cargo_price_per_mwh?: string;
  cargo_cost?: string;
  index_value?: string | null;
  waterfall?: { key: string; label: string; total: string; per_mwh: string }[];
  sensitivities?: { key: string; label: string; per: string; max_bid_total: string | null; max_bid_quoted: string | null }[];
  break_even_hub_price?: string | null;
  break_even_note?: string;
  hedges?: RegasHedgeDTO[];
  exposure?: RegasExposureDTO[];
  days?: RegasDayDTO[];
  cost_lines: RegasCostLineDTO[];
  reads: RegasReadDTO[];
  /** Hand prices against the live price for the same day; `far` ones are said in the answer. */
  hand_price_checks?: RegasHandPriceCheckDTO[];
  hand_price_far_from_live?: boolean;
  slot: { energy_mwh: string | null; source: string; days: number; first_day: string; last_day: string };
  assumptions: { key: string; text: string }[];
  prepare_hedge_orders: { enabled: false; note: string };
  auction_closes_in_seconds?: number;
  offer_expires_in_seconds?: number;
  offer_lapses_before_close?: boolean;
  contract?: RegasContractAnswerDTO["contract"];
  risks?: RegasContractAnswerDTO["risks"];
  question?: RegasContractAnswerDTO["question"];
  parties?: RegasPartiesDTO[];
  timing?: RegasContractAnswerDTO["timing"];
  window_note?: RegasContractAnswerDTO["window_note"];
  /** Why no reference slot price is given under the contract: "no_limit" or "minimum_unreachable". */
  limit_reason?: "no_limit" | "minimum_unreachable" | null;
  /** The quotation a hub's price is typed in when entered by hand (its own, rule 17). */
  price_units?: Record<string, string>;
  fx?: RegasContractAnswerDTO["fx"];
}

export interface RegasChoicesDTO {
  terminals: { terminal_id: string; name: string; hub: string; operator: string | null; country: string | null; link_only: boolean; firm_terms: boolean }[];
  owners: { counterparty_id: string; name: string; currency: string }[];
  books: { book_id: string; name: string }[];
  notices: { notice_key: string; title: string; facility_id?: string | null; facility_name: string | null; publisher_name?: string; opens_at_utc: string; closes_at_utc: string | null; offers_from: string | null; offers_to: string | null; quantity: number | null; quantity_unit: string | null; source_url: string }[];
  definition: {
    quotation: "per_mwh" | "per_slot";
    formats: string[];
    default_format: string;
    at_limit_within_pct: string;
    default_time_zone: string;
    offer_kinds: string[];
    pricing_periods: string[];
    default_pricing: string;
    default_tolerance_pct: string;
    price_units: string[];
    costs: { key: string; label: string; basis: string; from: string; default: string | null }[];
  };
  hedge_orders: { enabled: false; note: string };
  /** The desk's contract templates: starting points, copied into each case. */
  contract_templates?: { key: string; file: string; name?: string; role?: string; description?: string; terms?: RegasContractTerms; error?: string }[];
}

export interface RegasCasesDTO {
  cases: RegasCaseDTO[];
  choices: RegasChoicesDTO;
}

export interface RegasCaseAnswerDTO {
  case: RegasCaseDTO;
  answer: RegasAnswerDTO;
}

export interface RegasSnapshotDTO {
  snapshot_id: string;
  case_id: string;
  case_version: number;
  saved_by: string;
  saved_at_utc: string;
  note: string;
  state: RegasState;
  max_bid_quoted: string | null;
  max_bid_total: string | null;
  level: string | null;
  headroom: string | null;
  quotation: string | null;
  currency: string | null;
  simulated: boolean | null;
  hand_entered: string[];
}

export interface RegasWhatIfRowDTO {
  mandate_id: string;
  name: string;
  before: Record<string, unknown>;
  after: Record<string, unknown>;
}

export interface RegasWhatIfDTO {
  computed: boolean;
  booked: false;
  note?: string;
  missing?: string[];
  added?: { hub: string; month: string; net_mwh: string }[];
  mandates?: RegasWhatIfRowDTO[];
  credit?: { counterparty_id: string; before: Record<string, unknown>; after: Record<string, unknown>; marks_as_of: string | null } | null;
  options_allowed?: false;
  instruments?: string[];
}

/** The body a case is opened or changed with (the server checks every value). */
export interface RegasCaseBody {
  book_id?: string;
  version?: number;
  title?: string;
  terminal: { terminal_id?: string; name: string; hub: string };
  slot: { first_day: string; last_day: string; quantity: string; unit: string; factor?: string | null; source?: string };
  auction: { format: string; opens_at?: string | null; closes_at: string; time_zone: string; quotation: string; level?: string | null; notice_key?: string | null; link?: string | null };
  owner: { counterparty_id?: string | null; name: string };
  offer: { kind: string; price?: string; price_unit?: string; index_hub?: string; pricing?: string; pricing_month?: string; slope?: string; constant?: string; constant_unit?: string; tolerance_pct?: string; expires_at?: string | null };
  profile?: { weights?: string[] | null; mwh?: string[] | null; limits?: { min_mwh_d?: string; max_mwh_d?: string } };
  /** `{ template: key }` starts from a desk template; full terms replace the case's copy. */
  contract?: RegasContractTerms;
  arrival?: { planned_day?: string; tolerance_days?: number };
  delay_days?: number;
  costs?: Record<string, { value: string; link?: string }>;
  prices?: Record<string, { all?: string; days?: Record<string, string>; unit?: string }>;
  fx?: string;
  rate_pct?: string;
}
