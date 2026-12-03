/**
 * Pure Excel clipboard helper: turns a trading table into clean tab-separated values (TSV)
 * that paste directly into Excel / LibreOffice / Google Sheets with numeric cells ready for
 * SUM / VLOOKUP, no thousands separators, ASCII minus, and formula-injection protection.
 */
import { clipboardNumber } from "./answer/numbers.ts";

export type ExcelCellValue = string | number | boolean | null | undefined;

const FORMULA_PREFIX = /^[=+\-@\t\r]/;

/**
 * Format one cell for Excel TSV paste:
 * - Finite numbers use plain decimal digits with an ASCII minus and no grouping commas.
 * - Null/undefined/NaN become an empty cell (never "NaN" or "null").
 * - Strings strip tabs/newlines and guard against spreadsheet formula injection (`=`, `+`, `-`, `@`).
 */
export function formatExcelCell(value: ExcelCellValue, maxDecimals = 6): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") {
    return Number.isFinite(value) ? clipboardNumber(value, maxDecimals) : "";
  }
  if (typeof value === "boolean") return value ? "TRUE" : "FALSE";
  const cleaned = value.replace(/[\t\r\n]+/g, " ").trim();
  if (!cleaned) return "";
  // Pure signed decimal strings (e.g. "-1.963") stay numeric for Excel; anything else starting
  // with a formula trigger is neutralized with a leading apostrophe.
  if (FORMULA_PREFIX.test(cleaned) && !/^[+-]?\d+(?:\.\d+)?$/.test(cleaned)) {
    return `'${cleaned}`;
  }
  return cleaned;
}

/** Build a clean TSV string from headers and rows. */
export function toExcelTsv(
  headers: readonly string[],
  rows: readonly (readonly ExcelCellValue[])[],
  maxDecimals = 6,
  preamble: readonly string[] = [],
): string {
  const lines = [
    // What the table is, its source, time and units: one cell per line above the table (B8).
    ...preamble.map((line) => formatExcelCell(line, maxDecimals)),
    headers.map((header) => formatExcelCell(header, maxDecimals)).join("\t"),
    ...rows.map((row) => row.map((cell) => formatExcelCell(cell, maxDecimals)).join("\t")),
  ];
  return lines.join("\n");
}

/** Copy a table as Excel-ready TSV to the clipboard; returns false when clipboard is unavailable. */
export async function copyTableForExcel(
  headers: readonly string[],
  rows: readonly (readonly ExcelCellValue[])[],
  maxDecimals = 6,
  preamble: readonly string[] = [],
): Promise<boolean> {
  const tsv = toExcelTsv(headers, rows, maxDecimals, preamble);
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(tsv);
      return true;
    }
  } catch {
    return false;
  }
  return false;
}
