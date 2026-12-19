/**
 * Wire types of the carbon desk's position (`GET /api/portfolio/carbon-positions`): net tonnes
 * of EUA and UKA per book and contract, read from the ETRM's deals (a read copy: the ETRM is the
 * record) and valued at the firm's own end-of-day mark, else the licensed forward the caller may
 * read, else not valued. Prices stay in EUR/t (EUA) and GBP/t (UKA); nothing here converts.
 */

export type CarbonAllowance = "EUA" | "UKA";

/** `held`: the firm's mark. `indicative`: a licensed forward. `missing`: nothing to value it by. */
export type CarbonValuationState = "held" | "indicative" | "missing";

export interface CarbonDealDTO {
  trade_id: string;
  system: string;
  instrument: "spot" | "future" | "option" | "auction";
  side: "BUY" | "SELL";
  quantity_t: number;
  price: number | null;
  price_unit: string;
  strike: number | null;
  option_type: "call" | "put" | null;
  premium: number | null;
  trade_date: string;
  delivery_date: string;
  venue: string;
  counterparty: string;
  changed_at_utc: string | null;
}

export interface CarbonValuationDTO {
  state: CarbonValuationState;
  basis: "firm_mark" | "licensed_forward" | null;
  price: number | null;
  unit: string;
  as_of?: string;
  age_days?: number;
  /** In the server's words; the screen words the state itself (en and zh). */
  label?: string;
  reason?: string;
  /** The ETRM's own statement of where the mark comes from. */
  source?: string;
  /** The contract the price is for: spot for a December future that has expired. */
  contract_priced: string;
}

export interface CarbonPositionRowDTO {
  book_id: string;
  allowance: CarbonAllowance;
  kind: "spot" | "future";
  /** `spot` or `Dec-26`. */
  contract: string;
  contract_year: number;
  net_t: number;
  long_t: number;
  short_t: number;
  /** Spot and auction tonnes whose delivery date is after the day read (signed). */
  pending_delivery_t: number;
  /** A December future past its expiry: settled into allowances held, priced at spot. */
  expired: boolean;
  currency: string;
  unit: string;
  valuation: CarbonValuationDTO;
  value: number | null;
  provenance: { deals: CarbonDealDTO[] };
}

export interface CarbonOptionRowDTO {
  book_id: string;
  allowance: CarbonAllowance;
  contract: string;
  contract_year: number;
  option_type: "call" | "put" | "";
  long_notional_t: number;
  short_notional_t: number;
  strike_low: number | null;
  strike_high: number | null;
  currency: string;
  unit: string;
  /** Always null: the product holds no volatility model. */
  delta: null;
  delta_note: string;
  provenance: { deals: CarbonDealDTO[] };
}

export interface CarbonTotalDTO {
  allowance: CarbonAllowance;
  net_t: number;
  value: number;
  unvalued_t: number;
  currency: string;
  unit: string;
}

export interface CarbonPositionsDTO {
  as_of: string;
  rows: CarbonPositionRowDTO[];
  options: CarbonOptionRowDTO[];
  totals: CarbonTotalDTO[];
  statement: string;
  contract_ids: string[];
}
