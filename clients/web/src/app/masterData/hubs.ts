/**
 * Canonical frontend hub master data (Single Source of Truth).
 *
 * Every workspace (Desk Board, Prices, Sell-down, Answer bar) reads European gas hub lists
 * from here rather than declaring ad-hoc local arrays.
 */
import { BOARD_HUBS, type BoardHub } from "../model/traderBoardModel.ts";

/** Full set of European gas hubs recognised across desk search, spreads, and curves. */
export const EUROPEAN_GAS_HUBS = [
  "TTF",
  "NBP",
  "THE",
  "PEG",
  "ZTP",
  "PSV",
  "CEGH",
  "PVB",
  "ETF",
] as const;

export type EuropeanGasHub = (typeof EUROPEAN_GAS_HUBS)[number];

/** The six major European gas hubs shown by default on price boards, ladders, and curves. */
export const CORE_EUROPEAN_HUBS = [
  "TTF",
  "NBP",
  "THE",
  "PEG",
  "ZTP",
  "PSV",
] as const;

export type CoreEuropeanHub = (typeof CORE_EUROPEAN_HUBS)[number];

/** Hubs available for physical day-ahead / within-day sell-down planning (NBP first for UK/EU desk). */
export const SELL_DOWN_HUBS = [
  "NBP",
  "TTF",
  "THE",
  "PEG",
  "ZTP",
  "PSV",
  "PVB",
  "CEGH",
] as const;

export { BOARD_HUBS, type BoardHub };
