// Operations (stage 2): one rolling timeline of every physical flow. The model is pure; these
// tests pin the hard rules the screen rests on (states, statuses, deadlines in each hub's zone
// with the passed ones apart, no quantity added across hubs or days, the instruction sheet's
// stages, capacity held against need, the simulated mark) and the screen's wiring.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import type { CapacityBookingDTO, OperationsCellDTO, OperationsHubDTO, OperationsRowDTO, OperationsTimelineDTO } from "../src/api/client.ts";
import {
  balanceWord,
  canRecordStatus,
  capacityLines,
  cellWord,
  DAYS_SHOWN,
  deadlineLines,
  defaultSheetDay,
  filterRows,
  instructionSheet,
  linesToRecord,
  opsState,
  provisionalDays,
  quantityText,
  rowCapacity,
  sheetTable,
  statusWord,
  visibleDays,
} from "../src/app/model/operationsModel.ts";

const D0 = "2026-12-03";
const D1 = "2026-12-04";
const D2 = "2026-12-05";
const NOW = Date.parse("2026-12-03T09:00:00Z");

function cell(day: string, value: number, unit: "th/d" | "MWh/d", extra: Partial<OperationsCellDTO> = {}): OperationsCellDTO {
  const mwh = unit === "th/d" ? (value * 29.3071) / 1000 : value;
  return {
    gas_day: day,
    ref: `ref:${day}:${value}`,
    quantity: { value, unit, mwh } as OperationsCellDTO["quantity"],
    basis: "nominated",
    simulated: false,
    status: null,
    adjustments: [],
    ...extra,
  };
}

function status(state: string, extra: Record<string, unknown> = {}): OperationsCellDTO["status"] {
  return {
    step: "nomination",
    status: state,
    origin: "none",
    by: null,
    at_utc: null,
    note: null,
    deadline: { key: "nomination", at_utc: "2026-12-03T13:00:00Z" },
    urgency: null,
    mismatch: null,
    nominated: null,
    expected: null,
    ...extra,
  } as OperationsCellDTO["status"];
}

function row(key: string, group: OperationsRowDTO["group"], days: Record<string, OperationsCellDTO>, extra: Partial<OperationsRowDTO> = {}): OperationsRowDTO {
  return {
    key,
    ref: key,
    group,
    kind: group === "send_out" ? "lng_send_out" : group === "trades" ? "trade" : "supply",
    direction: "in",
    label: key,
    point: null,
    book_id: "book-a",
    book: "Desk A",
    cargo_id: null,
    simulated: false,
    days,
    ...extra,
  } as OperationsRowDTO;
}

function hubDay(day: string, net: number, unit: "th/d" | "MWh/d", state: string, cutoffs: { key: string; at_utc: string }[] = []) {
  return {
    gas_day: day,
    state,
    band: { mwh: 50 },
    in: { value: Math.max(net, 0), unit, mwh: Math.max(net, 0) },
    out: { value: Math.min(net, 0), unit, mwh: Math.min(net, 0) },
    net: { value: net, unit, mwh: net },
    cost_of_nothing: null,
    cutoffs,
    delegated: [],
    simulated: false,
    lines: 1,
  } as unknown as OperationsHubDTO["days"][number];
}

function timeline(hubs: OperationsHubDTO[], populated = true): OperationsTimelineDTO {
  return {
    as_of_utc: "2026-12-03T09:00:00+00:00",
    scope: {},
    days: [
      { gas_day: D0, which: "today", hours: 24, tracked: true },
      { gas_day: D1, which: "tomorrow", hours: 24, tracked: true },
      { gas_day: D2, which: "ahead", hours: 24, tracked: false },
    ],
    hubs,
    steps: [],
    statuses: ["to_send", "sent", "confirmed", "renominated", "mismatch_queried", "done"],
    populated,
    simulated: false,
    empty: populated ? null : { code: "no_flows", reason: "none", action: "add" },
    execution: "none",
  } as unknown as OperationsTimelineDTO;
}

const NBP: OperationsHubDTO = {
  hub: "NBP",
  unit: "th/d",
  currency: "GBP",
  rows: [
    row("entry-easington", "entry", {
      [D0]: cell(D0, 300_000, "th/d", { status: status("confirmed", { origin: "import", at_utc: "2026-12-02T15:00:00Z" }) }),
      [D1]: cell(D1, 300_000, "th/d", { status: status("to_send") }),
      [D2]: cell(D2, 300_000, "th/d", { basis: "contract_quantity" }),
    }, { point: "Easington", label: "Northern supply" }),
    row("trade-nbp", "trades", { [D1]: cell(D1, -100_000, "th/d", { basis: "booked" }) }, { kind: "trade", direction: "out" }),
  ],
  days: [
    hubDay(D0, 0, "th/d", "balanced"),
    hubDay(D1, 200_000, "th/d", "long", [{ key: "nomination", at_utc: "2026-12-03T13:00:00Z" }]),
    hubDay(D2, 300_000, "th/d", "long"),
  ],
} as unknown as OperationsHubDTO;

const TTF: OperationsHubDTO = {
  hub: "TTF",
  unit: "MWh/d",
  currency: "EUR",
  rows: [
    row("send-out-rotterdam", "send_out", {
      [D1]: cell(D1, 24_000, "MWh/d", { basis: "cargo_plan", simulated: true, status: status("sent", { step: "lng_send_out", origin: "manual", by: "colleague-b", at_utc: "2026-12-03T08:10:00Z", deadline: { key: "nomination", at_utc: "2026-12-03T12:00:00Z" } }) }),
      [D2]: cell(D2, 24_000, "MWh/d", { basis: "cargo_plan", simulated: true }),
    }, { label: "Rotterdam terminal", cargo_id: "cargo-1" }),
    row("schedule|out|offtake", "other", { [D0]: cell(D0, -5_000, "MWh/d", { basis: "scheduled" }), [D1]: cell(D1, -5_000, "MWh/d", { basis: "scheduled" }) }, { direction: "out", kind: "offtake" }),
  ],
  days: [
    hubDay(D0, -5_000, "MWh/d", "short", [{ key: "last_renomination", at_utc: "2026-12-04T02:00:00Z" }]),
    hubDay(D1, 19_000, "MWh/d", "long", [{ key: "nomination", at_utc: "2026-12-03T12:00:00Z" }]),
    hubDay(D2, 24_000, "MWh/d", "long"),
  ],
} as unknown as OperationsHubDTO;

const BOTH = timeline([NBP, TTF]);

test("pending reads, a failure says it failed, empty only after a successful empty read, stale keeps the answer", () => {
  assert.equal(opsState({ data: undefined, loading: true, error: null }), "loading");
  assert.equal(opsState({ data: undefined, loading: false, error: new Error("503") }), "error");
  assert.equal(opsState({ data: timeline([], false), loading: false, error: null }), "empty");
  assert.equal(opsState({ data: BOTH, loading: false, error: null }), "ready");
  // A failed refresh with an answer on screen: the answer stays, marked stale.
  assert.equal(opsState({ data: BOTH, loading: false, error: new Error("timeout") }), "stale");
  assert.equal(opsState({ data: timeline([], false), loading: false, error: new Error("x") }), "stale");
});

test("statuses read as the desk says them; a later day reads its basis, never a status", () => {
  assert.equal(statusWord("to_send"), "to_instruct");
  assert.equal(statusWord("sent"), "instructed");
  assert.equal(statusWord("confirmed"), "confirmed");
  assert.equal(statusWord("renominated"), "changed");
  assert.equal(statusWord("nonsense"), null);
  const entry = NBP.rows[0];
  assert.equal(cellWord(entry.days[D0], true), "confirmed");
  assert.equal(cellWord(entry.days[D1], true), "to_instruct");
  assert.equal(cellWord(entry.days[D2], false), "forecast");
  assert.equal(cellWord(TTF.rows[0].days[D2], false), "cargo_plan");
});

test("the days shown follow the width: 2560 eight, 1920 five, 1440 four", () => {
  assert.deepEqual(DAYS_SHOWN, { ultra: 8, wide: 5, desk: 4, tablet: 3, phone: 3 });
  assert.deepEqual(visibleDays(BOTH, 0, 2).map((day) => day.gas_day), [D0, D1]);
  // Paging past the end keeps a full window.
  assert.deepEqual(visibleDays(BOTH, 5, 2).map((day) => day.gas_day), [D1, D2]);
});

test("the source filter keeps one kind of flow", () => {
  assert.deepEqual(filterRows(NBP.rows, "beach").map((item) => item.key), ["entry-easington"]);
  assert.deepEqual(filterRows(NBP.rows, "trades").map((item) => item.key), ["trade-nbp"]);
  assert.deepEqual(filterRows(TTF.rows, "cargoes").map((item) => item.key), ["send-out-rotterdam"]);
  assert.equal(filterRows(NBP.rows, "all").length, 2);
});

test("deadlines: each hub in its zone, coming by time, the passed ones after them", () => {
  const lines = deadlineLines(BOTH, NOW);
  const coming = lines.filter((line) => !line.passed);
  assert.ok(coming.length >= 3);
  assert.deepEqual(coming.map((line) => line.atMs), [...coming.map((line) => line.atMs)].sort((a, b) => a - b));
  const nbp = lines.find((line) => line.hub === "NBP" && line.kind === "instruct");
  assert.equal(nbp?.timeZone, "Europe/London");
  assert.deepEqual(nbp?.labels, ["Northern supply"]);
  const ttf = lines.find((line) => line.hub === "TTF" && line.kind === "cutoff");
  assert.equal(ttf?.timeZone, "Europe/Berlin");
  // TTF's last renomination of today is open: the send-out is instructed on D+1 only, so today
  // has no open line and no renomination deadline is shown for it.
  assert.equal(lines.some((line) => line.kind === "renominate"), false);
  // After the cut-offs every line is passed and listed after the coming ones.
  const later = deadlineLines(BOTH, Date.parse("2026-12-03T14:00:00Z"));
  assert.ok(later.every((line) => line.passed));
});

test("no quantity is added across hubs or days: each figure is one hub on one gas day", () => {
  const sheet = instructionSheet(BOTH, D1);
  // Trade notifications are netted within the hub and day only, in the hub's own unit.
  assert.deepEqual(sheet.trades.map((trade) => [trade.hub, trade.unit, trade.quantity.value]), [["NBP", "th/d", -100_000]]);
  assert.deepEqual(new Set(sheet.lines.map((line) => line.unit)), new Set(["th/d", "MWh/d"]));
  const text = sheetTable(sheet, {
    title: "Sheet",
    hub: "Hub",
    point: "Point",
    flow: "Flow",
    quantity: "Quantity",
    unit: "Unit",
    status: "Status",
    trades: "trades",
    statusWord: (value) => value,
    tradeLabel: (count) => `Trades ${count}`,
  });
  // Every line carries its unit; there is no total row.
  for (const line of text.split("\n").slice(2)) assert.match(line, /\t(th\/d|MWh\/d)\t/);
  assert.doesNotMatch(text, /total/i);
});

test("the instruction sheet: prepared while a line is to instruct, then sent, then confirmed by the agent", () => {
  const sheet = instructionSheet(BOTH, D1);
  assert.equal(sheet.stage, "prepared");
  assert.equal(sheet.toInstruct, 1);
  assert.deepEqual(linesToRecord(sheet, "sent").map((line) => line.label), ["Northern supply"]);
  assert.deepEqual(linesToRecord(sheet, "confirmed").map((line) => line.label), ["Rotterdam terminal"]);
  // A colleague already instructed the send-out: the sheet says who and when.
  assert.deepEqual(sheet.lastManual, { by: "colleague-b", atUtc: "2026-12-03T08:10:00Z" });
  assert.equal(defaultSheetDay(BOTH), D1);
  const today = instructionSheet(BOTH, D0);
  assert.equal(today.stage, "confirmed");
  assert.equal(linesToRecord(today, "sent").length, 0);
  // A day without a nominated line has nothing to instruct.
  assert.equal(instructionSheet(BOTH, D2).stage, "empty");
});

test("a hub's balance says what is still to sell or buy; a day without its schedule is provisional", () => {
  assert.equal(balanceWord(NBP.days[1], false), "to_sell");
  assert.equal(balanceWord(TTF.days[0], false), "to_buy");
  assert.equal(balanceWord(NBP.days[0], false), "in_band");
  // The offtake is scheduled for D and D+1 only: D+2's TTF net is not a position.
  assert.deepEqual([...provisionalDays(TTF, [D0, D1, D2])], [D2]);
  assert.equal(balanceWord(TTF.days[2], true), "provisional");
});

test("capacity held against the flows through the facility, in MWh/d; a slot is listed, not compared", () => {
  const booking = (extra: Partial<CapacityBookingDTO>): CapacityBookingDTO =>
    ({
      booking_id: "b1",
      facility_id: "easington-entry",
      facility_name: "Easington entry",
      kind: "entry",
      direction: "ENTRY",
      product: "DAILY",
      quantity: 6000,
      quantity_unit: "MWh/d",
      quantity_basis: "per_day",
      first_gas_day: D0,
      last_gas_day: D2,
      released_at_utc: null,
      ...extra,
    }) as unknown as CapacityBookingDTO;
  const lines = capacityLines(BOTH, [booking({})], D1);
  assert.equal(lines.length, 1);
  assert.equal(lines[0].hub, "NBP");
  assert.ok(Math.abs(lines[0].neededMwh - 8792.13) < 0.01);
  assert.ok((lines[0].shortMwh ?? 0) > 2792);
  assert.equal(rowCapacity(lines, NBP.rows[0]), lines[0]);
  const slot = capacityLines(BOTH, [booking({ quantity_unit: "slots", quantity_basis: "total" })], D1);
  assert.equal(slot[0].heldMwh, null);
  assert.equal(slot[0].shortMwh, null);
  // A booking not in force on the day, or released, is not held.
  assert.equal(capacityLines(BOTH, [booking({ first_gas_day: D2 })], D1).length, 0);
  assert.equal(capacityLines(BOTH, [booking({ released_at_utc: "2026-12-01T00:00:00Z" })], D1).length, 0);
});

test("recording is offered from the server's permission answer, never from a persona", () => {
  assert.equal(canRecordStatus(["portfolio.read", "gas_day.record"]), true);
  assert.equal(canRecordStatus(["portfolio.read"]), false);
  assert.equal(canRecordStatus(undefined), false);
});

test("quantities: native unit, true minus, signed into the hub", () => {
  assert.equal(quantityText(300_000, "th/d"), "+300,000");
  assert.equal(quantityText(-5_000, "MWh/d"), "−5,000");
  assert.equal(quantityText(12.34, "MWh/d"), "+12.3");
  assert.equal(quantityText(0, "MWh/d"), "0");
  assert.equal(quantityText(null, "MWh/d"), "–");
});

test("the screen: a simulated figure carries its mark, no empty sentence while reading, no ISO date, nothing sent", () => {
  const source = readFileSync(new URL("../src/components/operations/OperationsScreen.tsx", import.meta.url), "utf8");
  // Every quantity cell that can be simulated draws the mark.
  assert.match(source, /cell\.simulated && pills \? <SimTag/);
  assert.match(source, /summary\.simulated && pills \? <SimTag/);
  // The empty sentence is drawn only in the "empty" state, after the read answered.
  assert.match(source, /state === "loading" \? \([\s\S]*?state === "error" \?[\s\S]*?state === "empty" \?/);
  // Days are written as desk days, never as an ISO date.
  assert.doesNotMatch(source, />\s*\{(day|cell|line)\.(gas_day|gasDay)\}\s*</);
  // The product prepares; a person sends. No call sends a nomination.
  assert.doesNotMatch(source, /api\.(submit|send|nominate)/i);
  // Recording needs the server's permission answer and is never offered on a stale screen.
  assert.match(source, /canRecord=\{canRecord && !glance && state !== "stale"\}/);
});

test("right after sign-in the three areas' landing reads are read into the cache, with the screens' own keys", () => {
  const prefetch = readFileSync(new URL("../src/app/data/landingPrefetch.ts", import.meta.url), "utf8");
  const controller = readFileSync(new URL("../src/app/hooks/useAppController.ts", import.meta.url), "utf8");
  const opportunities = readFileSync(new URL("../src/components/opportunities/OpportunitiesScreen.tsx", import.meta.url), "utf8");
  const operations = readFileSync(new URL("../src/components/operations/OperationsScreen.tsx", import.meta.url), "utf8");
  const book = readFileSync(new URL("../src/components/MarketPositioningWorkspace.tsx", import.meta.url), "utf8");
  // Started once per signed-in principal, not after the workspace batch.
  assert.match(controller, /prefetchLandings\(useApiStore\.getState\(\)\.currentUser\?\.permissions\);\n\s*\}, \[warmPrincipal\]\);/);
  for (const key of ['readKey("/opportunities")', 'readKey("/portfolio/position-ladder", { months: 15 })', 'readKey("/desk/deals/pnl", { day: gasDay']) {
    assert.ok(opportunities.includes(key), `Opportunities reads ${key}`);
  }
  assert.match(prefetch, /readKey\("\/desk\/deals\/pnl", \{ day: gasDayOf\(nowMs\) \}\)/);
  assert.match(book, /useCachedRead\("\/portfolio\/books"/);
  assert.match(prefetch, /key: "\/portfolio\/books"/);
  // Operations reads through the very key and fetcher the prefetch fills.
  assert.match(operations, /useCachedRead<OperationsTimelineDTO>\(operationsTimelineKey\(\), readOperationsTimeline/);
  assert.match(operations, /capacityBookingsKey\(\), readCapacityBookings/);
  // Only what the identity may read; a failure is swallowed (a head start, never a dependency).
  assert.match(prefetch, /held\.has\(read\.permission\)/);
  assert.match(prefetch, /\.catch\(\(\) => undefined\)/);
});

test("found in use: a passed deadline names its zone, a stale timeline states its age once, the sheet copies as a table", () => {
  const source = readFileSync(new URL("../src/components/operations/OperationsScreen.tsx", import.meta.url), "utf8");
  const en = JSON.parse(readFileSync(new URL("../src/i18n/en.json", import.meta.url), "utf8")) as Record<string, string>;
  // "passed 13:00" named no zone; the passed line says when in the hub's zone.
  assert.match(source, /line\.passed \? \(figure \? words\.passed\(figure\.at\) : ""\)/);
  // The stale line holds the age; the toolbar's "as of" is not repeated beside it.
  assert.match(source, /state === "stale" \? null : <span className="nx-meta ops-asof">/);
  assert.doesNotMatch(en["ops.stale"], /as of \{\{time\}\}/);
  // What is copied is shown cell for cell, and "1 lines" is one line.
  assert.match(source, /className="ops-sheet-table"/);
  assert.equal(en["ops.sheet.trade_label_one"], "Hub trades, {{count}} line");
  assert.equal(en["ops.sheet.trade_label_other"], "Hub trades, {{count}} lines");
});
