import assert from "node:assert/strict";
import test from "node:test";

import type { MarketQuoteDTO } from "../src/api/client.ts";
import { BOARD_HUBS, boardContracts, buildBoard } from "../src/app/model/traderBoardModel.ts";
import {
  computeTickDirections,
  reconcileBoardCells,
} from "../src/components/traderBoard/useBatchedBoard.ts";

function makeQuote(
  hub: string,
  product: string,
  bid: number,
  ask: number,
  deliveryStart = "2026-12-02T05:00:00Z",
  deliveryEnd = "2026-12-03T05:00:00Z",
): MarketQuoteDTO {
  return {
    quote_id: `q-${hub}-${product}`,
    source_system: "EEX",
    venue: "EEX",
    instrument_id: `inst-${hub}-${product}`,
    hub,
    product,
    delivery_start_utc: deliveryStart,
    delivery_end_utc: deliveryEnd,
    bid_price: bid,
    ask_price: ask,
    last_price: (bid + ask) / 2,
    currency: hub === "NBP" ? "GBP" : "EUR",
    unit: "MWh",
    observed_at_utc: "2026-12-01T10:00:30Z",
    received_at_utc: "2026-12-01T10:00:30Z",
    source_reference: "ref",
    freshness: "live",
    quality_score: 1,
    simulated: false,
    stale_after_seconds: 120,
  };
}

const contracts = boardContracts("2026-12-01");
const nowMs = Date.parse("2026-12-01T10:01:00Z");

test("reconcileBoardCells preserves exact object references for unchanged cells and rows", () => {
  const q1 = [
    makeQuote("TTF", "day-ahead", 38.0, 38.2),
    makeQuote("NBP", "day-ahead", 36.0, 36.2),
    makeQuote("TTF", "month-ahead", 40.0, 40.2, "2027-01-01T05:00:00Z", "2027-02-01T05:00:00Z"),
  ];
  const grid1 = buildBoard(q1, contracts, BOARD_HUBS, nowMs);

  // Only TTF DA ticks up; NBP DA and TTF M1 are untouched.
  const q2 = [
    makeQuote("TTF", "day-ahead", 38.4, 38.6),
    makeQuote("NBP", "day-ahead", 36.0, 36.2),
    makeQuote("TTF", "month-ahead", 40.0, 40.2, "2027-01-01T05:00:00Z", "2027-02-01T05:00:00Z"),
  ];
  const grid2 = reconcileBoardCells(grid1, buildBoard(q2, contracts, BOARD_HUBS, nowMs));

  assert.notEqual(grid2, grid1);
  assert.notEqual(grid2.DA.TTF, grid1.DA.TTF);
  assert.equal(grid2.DA.NBP, grid1.DA.NBP);
  assert.equal(grid2.DA.THE, grid1.DA.THE);
  assert.equal(grid2.M1, grid1.M1);
  assert.equal(grid2.Q1, grid1.Q1);

  // Identical rebuild returns exact same top-level grid object.
  const grid3 = reconcileBoardCells(grid2, buildBoard(q2, contracts, BOARD_HUBS, nowMs));
  assert.equal(grid3, grid2);
});

test("computeTickDirections flags only cells whose numeric price moved", () => {
  const q1 = [
    makeQuote("TTF", "day-ahead", 38.0, 38.2),
    makeQuote("THE", "day-ahead", 39.0, 39.2),
    makeQuote("ZTP", "day-ahead", 37.5, 37.7),
  ];
  const q2 = [
    makeQuote("TTF", "day-ahead", 38.5, 38.7),
    makeQuote("THE", "day-ahead", 38.4, 38.6),
    makeQuote("ZTP", "day-ahead", 37.5, 37.7),
  ];
  const g1 = buildBoard(q1, contracts, BOARD_HUBS, nowMs);
  const g2 = reconcileBoardCells(g1, buildBoard(q2, contracts, BOARD_HUBS, nowMs));

  assert.deepEqual(computeTickDirections(g1, g2), {
    "DA:TTF": "up",
    "DA:THE": "down",
  });
});
