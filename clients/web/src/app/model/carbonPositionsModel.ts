/**
 * How the carbon position reads on screen (EUA and UKA, in tonnes and the allowance's own price
 * unit). The server decides what is held and how it is valued; nothing is worked out here but
 * grouping, signs and which words to use. No figure is converted: EUA stays EUR/t, UKA GBP/t.
 */
import type {
  CarbonAllowance,
  CarbonPositionRowDTO,
  CarbonTotalDTO,
  CarbonValuationDTO,
} from "@/api/carbon";
import type { StatusTone } from "@/components/ui/StatusBadge";

/** The firm's own mark reads settled; a licensed forward is indicative; nothing is plain. */
export function valuationTone(state: CarbonValuationDTO["state"]): StatusTone {
  if (state === "held") return "ok";
  if (state === "indicative") return "watch";
  return "neutral";
}

export function valuationKey(valuation: Pick<CarbonValuationDTO, "state" | "basis">): string {
  if (valuation.state === "missing") return "carbon.valuation_missing";
  return valuation.basis === "firm_mark" ? "carbon.valuation_firm_mark" : "carbon.valuation_forward";
}

/** `long`, `short` or `flat`: the side the net tonnes lie on. */
export function sideOf(netTonnes: number): "long" | "short" | "flat" {
  if (netTonnes > 0) return "long";
  if (netTonnes < 0) return "short";
  return "flat";
}

/** Tonnes as the desk reads them: a sign, thousands, no decimals. */
export function formatTonnes(value: number, locale: string): string {
  const text = Math.abs(value).toLocaleString(locale, { maximumFractionDigits: 0 });
  if (value > 0) return `+${text}`;
  return value < 0 ? `−${text}` : text;
}

/** A price in the allowance's own unit: `71.55 EUR/t`; the unit is never dropped. */
export function formatPrice(value: number | null, unit: string, locale: string): string {
  if (value === null) return "";
  return `${value.toLocaleString(locale, { minimumFractionDigits: 2, maximumFractionDigits: 4 })} ${unit}`;
}

/** A value in the allowance's currency: `EUR 2,136,000`. */
export function formatValue(value: number | null, currency: string, locale: string): string {
  if (value === null) return "";
  const text = Math.abs(value).toLocaleString(locale, { maximumFractionDigits: 0 });
  return `${value < 0 ? "−" : ""}${currency} ${text}`;
}

export interface BookGroup {
  book: string;
  rows: CarbonPositionRowDTO[];
}

/** Rows grouped by book, books and rows in the order the server sent them. */
export function groupByBook(rows: CarbonPositionRowDTO[]): BookGroup[] {
  const groups = new Map<string, CarbonPositionRowDTO[]>();
  for (const row of rows) groups.set(row.book_id, [...(groups.get(row.book_id) ?? []), row]);
  return [...groups].map(([book, items]) => ({ book, rows: items }));
}

/** The one line a total reads as, per allowance: tonnes, value, and what is not valued. */
export function totalParts(total: CarbonTotalDTO, locale: string): { net: string; value: string; unvalued: string | null } {
  return {
    net: formatTonnes(total.net_t, locale),
    value: formatValue(total.value, total.currency, locale),
    unvalued: total.unvalued_t > 0 ? formatTonnes(total.unvalued_t, locale).replace(/^\+/, "") : null,
  };
}

export function allowanceCurrency(allowance: CarbonAllowance): "EUR" | "GBP" {
  return allowance === "EUA" ? "EUR" : "GBP";
}
