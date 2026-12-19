/** The carbon position on screen (`src/app/model/carbonPositionsModel.ts`). */
import assert from "node:assert/strict";
import test from "node:test";

import type { CarbonPositionRowDTO } from "../src/api/carbon.ts";
import {
  allowanceCurrency,
  formatPrice,
  formatTonnes,
  formatValue,
  groupByBook,
  sideOf,
  totalParts,
  valuationKey,
  valuationTone,
} from "../src/app/model/carbonPositionsModel.ts";

const row = (book: string, contract: string): CarbonPositionRowDTO => ({
  book_id: book,
  allowance: "EUA",
  kind: "future",
  contract,
  contract_year: 2026,
  net_t: 1,
  long_t: 1,
  short_t: 0,
  pending_delivery_t: 0,
  expired: false,
  currency: "EUR",
  unit: "EUR/t",
  valuation: { state: "missing", basis: null, price: null, unit: "EUR/t", contract_priced: contract },
  value: null,
  provenance: { deals: [] },
});

test("the firm's mark reads settled, a licensed forward is a watch, nothing is plain", () => {
  assert.equal(valuationTone("held"), "ok");
  assert.equal(valuationTone("indicative"), "watch");
  assert.equal(valuationTone("missing"), "neutral");
  assert.equal(valuationKey({ state: "held", basis: "firm_mark" }), "carbon.valuation_firm_mark");
  assert.equal(valuationKey({ state: "indicative", basis: "licensed_forward" }), "carbon.valuation_forward");
  assert.equal(valuationKey({ state: "missing", basis: null }), "carbon.valuation_missing");
});

test("tonnes carry a sign and no decimals; prices keep their own unit; values their currency", () => {
  assert.equal(formatTonnes(50000, "en-GB"), "+50,000");
  assert.equal(formatTonnes(-1500.4, "en-GB"), "−1,500");
  assert.equal(formatTonnes(0, "en-GB"), "0");
  assert.equal(formatPrice(71.55, "EUR/t", "en-GB"), "71.55 EUR/t");
  assert.equal(formatPrice(48.1, "GBP/t", "en-GB"), "48.10 GBP/t");
  assert.equal(formatPrice(null, "EUR/t", "en-GB"), "");
  assert.equal(formatValue(2136000, "EUR", "en-GB"), "EUR 2,136,000");
  assert.equal(formatValue(-950, "GBP", "en-GB"), "−GBP 950");
  assert.equal(formatValue(null, "EUR", "en-GB"), "");
  assert.equal(allowanceCurrency("EUA"), "EUR");
  assert.equal(allowanceCurrency("UKA"), "GBP");
});

test("a position is long, short or flat", () => {
  assert.deepEqual([sideOf(5), sideOf(-5), sideOf(0)], ["long", "short", "flat"]);
});

test("rows group by book in the order sent", () => {
  const groups = groupByBook([row("B", "Dec-26"), row("A", "Dec-26"), row("B", "spot")]);
  assert.deepEqual(
    groups.map((group) => [group.book, group.rows.map((item) => item.contract)]),
    [
      ["B", ["Dec-26", "spot"]],
      ["A", ["Dec-26"]],
    ],
  );
});

test("a total names what is not valued, and says nothing when all of it is", () => {
  const total = { allowance: "EUA" as const, net_t: 38000, value: 2700000, unvalued_t: 8000, currency: "EUR", unit: "EUR/t" };
  assert.deepEqual(totalParts(total, "en-GB"), { net: "+38,000", value: "EUR 2,700,000", unvalued: "8,000" });
  assert.equal(totalParts({ ...total, unvalued_t: 0 }, "en-GB").unvalued, null);
});
