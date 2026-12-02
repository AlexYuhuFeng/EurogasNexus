import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { formatExcelCell, toExcelTsv } from "../src/app/excelClipboard.ts";
import { BOARD_HUBS, CORE_EUROPEAN_HUBS, EUROPEAN_GAS_HUBS, SELL_DOWN_HUBS } from "../src/app/masterData/hubs.ts";

test("formatExcelCell emits plain numeric values without commas and neutralizes formula injection", () => {
  assert.equal(formatExcelCell(12345.6789, 2), "12345.68");
  assert.equal(formatExcelCell(-1.963, 3), "-1.963");
  assert.equal(formatExcelCell(null), "");
  assert.equal(formatExcelCell(Number.NaN), "");
  assert.equal(formatExcelCell("TTF\tDA\nline2"), "TTF DA line2");
  assert.equal(formatExcelCell("=SUM(A1:A10)"), "'=SUM(A1:A10)");
  assert.equal(formatExcelCell("+cmd|' /C calc'!A0"), "'+cmd|' /C calc'!A0");
  assert.equal(formatExcelCell("@HYPERLINK"), "'@HYPERLINK");
  // Pure signed numeric strings remain pasteable as numbers.
  assert.equal(formatExcelCell("-0.987"), "-0.987");
});

test("toExcelTsv joins headers and rows with tabs and newlines", () => {
  const tsv = toExcelTsv(
    ["Pair", "Front month", "Net"],
    [
      ["NBP - TTF", -1.963, -0.987],
      ["THE - TTF", 0.845, null],
    ],
    3,
  );
  assert.equal(tsv, "Pair\tFront month\tNet\nNBP - TTF\t-1.963\t-0.987\nTHE - TTF\t0.845\t");
});

test("canonical hub master data covers all core, desk board, and sell-down hubs", () => {
  for (const hub of [...CORE_EUROPEAN_HUBS, ...BOARD_HUBS, ...SELL_DOWN_HUBS]) {
    assert.ok((EUROPEAN_GAS_HUBS as readonly string[]).includes(hub), `hub ${hub} missing from EUROPEAN_GAS_HUBS`);
  }
});

test("Excel clipboard i18n keys exist in both English and Chinese", () => {
  const en = JSON.parse(readFileSync(new URL("../src/i18n/en.json", import.meta.url), "utf8"));
  const zh = JSON.parse(readFileSync(new URL("../src/i18n/zh.json", import.meta.url), "utf8"));
  for (const key of ["excel.copy", "excel.copied", "excel.copy_title"]) {
    assert.ok(en[key]?.trim(), `en missing ${key}`);
    assert.ok(zh[key]?.trim(), `zh missing ${key}`);
    assert.notEqual(en[key], zh[key], `${key} must be translated`);
  }
});
