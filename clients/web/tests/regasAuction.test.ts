/**
 * The regas auction desk on screen (Desk → Cargoes → Regas auctions): the states' words and
 * tones, the countdowns, the auction window's time zone, the request bodies, and the live
 * wiring (the answer re-reads on price, FX, mark and limit notices through the session's one
 * live stream). Nothing here bids or orders.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test, { after } from "node:test";

import type { RegasCaseInputsDTO } from "../src/api/regasAuction.ts";
import {
  REGAS_LIVE_MS,
  REGAS_LIVE_TOPICS,
  bodyFromInputs,
  contractBlanks,
  contractRoleLabel,
  countdownText,
  deadlineInZone,
  deadlineTone,
  draftGaps,
  draftFromNotice,
  draftToBody,
  emptyDraft,
  hasOwnerStatement,
  isBidLevel,
  missingSummary,
  paysRemuneration,
  quotedUnit,
  referenceLabelKey,
  secondsUntil,
  setTerm,
  slotDays,
  stateTone,
  stopHeadline,
  utcToZoned,
  windowMove,
  withCost,
  withHandPrice,
  withContractTerm,
  withLevel,
  withProfile,
  zonedToUtc,
} from "../src/app/model/regasAuctionModel.ts";
import { MARKET_TASKS } from "../src/app/model/marketCockpitModel.ts";
import { PRODUCT_MODES, modeLocationFor } from "../src/app/navigation/modeNavigation.ts";

import { closeApiStoreHarness, loadApiStore } from "./support/apiStoreHarness.ts";

// The live hook imports through the app's aliases: the harness's Vite server resolves them.
after(closeApiStoreHarness);
type UseLiveModule = typeof import("../src/app/hooks/useLive.ts");

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");

test("the three headroom states read room, at the limit and stop in green, amber and red", () => {
  assert.equal(stateTone("room"), "ok");
  assert.equal(stateTone("at_limit"), "watch");
  assert.equal(stateTone("stop"), "breach");
  assert.equal(stateTone("illustration"), "simulated");
  assert.equal(stateTone("missing_inputs"), "watch");
  assert.equal(stateTone("no_level"), "neutral");
  assert.equal(isBidLevel({ computed: true, simulated: false }), true);
  assert.equal(isBidLevel({ computed: true, simulated: true }), false, "a simulated answer is never a bid level");
  assert.equal(isBidLevel({ computed: false, simulated: false }), false);
});

test("countdowns and their urgency follow the alert lead times", () => {
  assert.equal(countdownText(2 * 86_400 + 4 * 3_600 + 5 * 60), "2d 04:05");
  assert.equal(countdownText(3_725), "01:02:05");
  assert.equal(countdownText(0, "closed"), "closed");
  assert.equal(countdownText(null), "–");
  const now = Date.parse("2026-12-02T15:00:00Z");
  assert.equal(secondsUntil("2026-12-02T16:00:00Z", now), 3_600);
  assert.equal(deadlineTone(3 * 3_600), "neutral");
  assert.equal(deadlineTone(90 * 60), "watch");
  assert.equal(deadlineTone(20 * 60), "breach");
  assert.equal(deadlineTone(-1), "stale");
});

test("the auction window is entered in the operator's time zone and sent in UTC", () => {
  assert.equal(zonedToUtc("2026-12-02T17:00", "Europe/Amsterdam"), "2026-12-02T16:00:00Z");
  assert.equal(zonedToUtc("2027-07-01T09:30", "Europe/Amsterdam"), "2027-07-01T07:30:00Z");
  assert.equal(zonedToUtc("2026-12-02T17:00", "Europe/London"), "2026-12-02T17:00:00Z");
  assert.equal(utcToZoned("2026-12-02T16:00:00Z", "Europe/Amsterdam"), "2026-12-02T17:00");
  assert.equal(zonedToUtc("not a time", "Europe/Amsterdam"), null);
});

test("a new case body carries only what the trader entered, and says what is still needed", () => {
  const draft = emptyDraft(undefined);
  assert.deepEqual(draftGaps(draft), ["book", "terminal", "slot_days", "quantity", "closes", "owner", "price"]);
  const filled = {
    ...draft,
    book_id: "desk-a",
    terminal_id: "north-quay",
    terminal_name: "North Quay (Northport)",
    hub: "TTF",
    first_day: "2027-01-10",
    last_day: "2027-01-13",
    quantity: "1000",
    closes_local: "2026-12-02T17:00",
    owner_id: "owner-1",
    owner_name: "Cargo Owner One",
    price: "28.00",
    costs: { berthing: { value: "120000", link: "https://example.org/t" }, storage: { value: "", link: "" } },
  };
  assert.deepEqual(draftGaps(filled), []);
  const body = draftToBody(filled);
  assert.equal(body.auction.closes_at, "2026-12-02T16:00:00Z");
  assert.deepEqual(body.costs, { berthing: { value: "120000", link: "https://example.org/t" } });
  assert.equal(body.prices, undefined, "no hand price unless one is typed");
  assert.equal(body.terminal.terminal_id, "north-quay");
});

test("changing a stored case keeps its version and every hand entry", () => {
  const inputs: RegasCaseInputsDTO = {
    schema: 1,
    title: "North Quay slot",
    terminal: { terminal_id: "north-quay", name: "North Quay", hub: "TTF", by_hand: false },
    slot: { first_day: "2027-01-10", last_day: "2027-01-13", quantity: "1000", unit: "GWh", factor: null, factor_source: null },
    auction: { format: "rising_rounds", opens_at: null, closes_at: "2026-12-02T16:00:00Z", time_zone: "Europe/Amsterdam", quotation: "per_mwh", level: { value: "0.40", by: "a", at: "x" }, level_history: [], notice_key: null, link: null },
    owner: { counterparty_id: "owner-1", name: "Owner", by_hand: false },
    offer: { kind: "fixed", price: "28.00", price_unit: "EUR/MWh", tolerance_pct: "5", expires_at: null },
    profile: { weights: null },
    delay_days: 0,
    costs: { berthing: { value: "120000", by: "a", at: "x", link: "https://example.org/t" } },
    prices: { TTF: { all: { value: "30.60", by: "a", at: "x" } } },
    fx: null,
    rate_pct: { value: "2.5", by: "a", at: "x" },
  };
  const body = bodyFromInputs(inputs, 3);
  assert.equal(body.version, 3);
  assert.deepEqual(body.costs, { berthing: { value: "120000", link: "https://example.org/t" } });
  assert.deepEqual(body.prices, { TTF: { all: "30.60" } });
  assert.equal(body.rate_pct, "2.5");
  assert.equal(withLevel(body, "0.55").auction.level, "0.55");
  assert.equal(withLevel(body, " ").auction.level, null);
  assert.deepEqual(withCost(body, "storage", "5000").costs?.storage, { value: "5000" });
  assert.equal(withCost(body, "berthing", "").costs?.berthing, undefined);
  assert.deepEqual(withHandPrice(body, "TTF", "").prices?.TTF, {});
});

test("missing inputs are grouped: one line per hub's prices", () => {
  assert.deepEqual(missingSummary(["price:TTF:2027-01-10", "price:TTF:2027-01-11", "cost:berthing", "financing_rate"]), [
    { kind: "price", what: "TTF", count: 2 },
    { kind: "cost", what: "berthing", count: 1 },
    { kind: "financing_rate", what: "financing_rate", count: 1 },
  ]);
  assert.equal(quotedUnit({ currency: "EUR", quotation: "per_mwh" }), "EUR/MWh");
  assert.equal(quotedUnit({ currency: "GBP", quotation: "per_slot" }), "GBP");
});

test("the answer re-reads on price, FX, mark and limit notices, a burst once", async () => {
  const { createLiveRereader } = await (await loadApiStore()).load<UseLiveModule>("/src/app/hooks/useLive.ts");
  assert.deepEqual([...REGAS_LIVE_TOPICS], ["prices", "book"]);
  let now = 0;
  const pending: Array<{ fn: () => void; at: number }> = [];
  let fired = 0;
  const rereader = createLiveRereader(() => (fired += 1), REGAS_LIVE_MS, [], 250, () => now, {
    set: (fn, ms) => { const entry = { fn, at: now + ms }; pending.push(entry); return entry; },
    clear: (handle) => { const index = pending.indexOf(handle as (typeof pending)[number]); if (index >= 0) pending.splice(index, 1); },
  });
  rereader.notice("prices");
  rereader.notice("prices");
  rereader.notice("book");
  assert.equal(fired, 1, "the first notice re-reads at once");
  now = REGAS_LIVE_MS;
  pending.splice(0).forEach((entry) => entry.fn());
  assert.equal(fired, 2, "the rest of the burst re-reads once at the end of the interval");
  const panel = read("../src/components/RegasAuctionPanel.tsx");
  assert.match(panel, /useLiveTopics\(REGAS_LIVE_TOPICS, read\.refresh, \{ minIntervalMs: REGAS_LIVE_MS \}\)/);
  assert.match(panel, /useNow\(1_000\)/, "the countdowns tick every second");
});

test("the tool is a case opened from the Opportunities list, not a tab, and never orders", () => {
  assert.ok(MARKET_TASKS.includes("auctions"));
  // Web client design: the case (Quote, Netback, Outcome) is a parked task of Opportunities.
  const opportunities = PRODUCT_MODES.find((mode) => mode.id === "opportunities")!;
  const auctions = opportunities.tasks.find((task) => task.id === "auctions")!;
  assert.equal(auctions.pageTask, "auctions");
  assert.equal(auctions.parked, true, "not a tab of its own");
  assert.equal(modeLocationFor("market", "auctions")?.task.id, "auctions");
  assert.equal(modeLocationFor("market", "netback")?.task.id, "netback");
  const panel = read("../src/components/RegasAuctionPanel.tsx");
  assert.match(panel, /<Button size="sm" disabled title=\{answer\.prepare_hedge_orders\.note\} data-regas-prepare-orders="">/);
  assert.doesNotMatch(panel, /submit(Bid|Order)|placeOrder|sendOrder/);
  const css = read("../src/components/regas-auction.css");
  // Colours, sizes and spacing are tokens (npm run lint:css checks the file); only breakpoints and
  // the hairline border are raw.
  const body = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/@media[^{]*\{/g, "");
  assert.doesNotMatch(body, /#[0-9a-f]{3,6}\b|\b(?!1px)\d+px/i, "tokens only");
});

test("every regas string has English and Chinese", () => {
  const en = JSON.parse(read("../src/i18n/en.json")) as Record<string, string>;
  const zh = JSON.parse(read("../src/i18n/zh.json")) as Record<string, string>;
  const keys = Object.keys(en).filter((key) => key.startsWith("regas.") || key.startsWith("lng.view."));
  assert.ok(keys.length > 150);
  for (const key of keys) {
    assert.ok(zh[key], `zh ${key}`);
  }
  for (const state of ["room", "at_limit", "stop", "no_level", "illustration", "missing_inputs", "bid_limit_undefined", "bid_limit_unbound"]) {
    assert.ok(en[`regas.state.${state}`] && zh[`regas.state.${state}`], state);
  }
});

test("a fetched slot offer fills the case: window, slot days, size in m³ LNG and the terminal", () => {
  const draft = emptyDraft(undefined);
  const notice = {
    notice_key: "example-operator-slots:south-quay:ht901:2027-03-03",
    title: "South Quay regasification slot HT901",
    facility_id: "south-quay",
    facility_name: "South Quay",
    opens_at_utc: "2027-01-14T10:00:00+00:00",
    closes_at_utc: null,
    offers_from: "2027-03-03",
    offers_to: "2027-03-09",
    quantity: 99000,
    quantity_unit: "m3_lng",
    source_url: "https://operator.example/news/x",
  };
  const terminals = [{ terminal_id: "south-quay", name: "South Quay", hub: "ZTP", operator: null, country: "BE", link_only: false, firm_terms: false }];
  const filled = draftFromNotice(draft, notice, terminals);
  assert.equal(filled.terminal_id, "south-quay");
  assert.equal(filled.hub, "ZTP");
  assert.equal(filled.unit, "m3_lng");
  assert.equal(filled.quantity, "99000");
  assert.equal(filled.first_day, "2027-03-03");
  assert.equal(filled.notice_key, notice.notice_key);
  // A notice naming a terminal the desk does not hold leaves the terminal to the trader.
  assert.equal(draftFromNotice(draft, { ...notice, facility_id: "elsewhere" }, terminals).terminal_id, draft.terminal_id);
});

test("a contract's blank figures are found, entered and sent back with the rest kept", () => {
  const terms = {
    name: "Agency: fixed fee",
    role: "agency",
    element: [
      { key: "regas_fee", label: "Regasification fee", measure: "per_cargo", source: "published", figure: "regas" },
      { key: "demurrage", label: "Demurrage", measure: "per_day", source: "contract", value: "" },
    ],
    remuneration: { paid_by: "owner", fixed: [{ amount: { value: "0.10", by: "a", at: "x" }, basis: "per_mwh_sent_out" }] },
    bid_limit: { measured_against: "owner", minimum: "", basis: "per_mwh_unloaded" },
  };
  const blanks = contractBlanks(terms);
  // A published cost not held is entered on its cost line, not here; a stamped figure is held.
  assert.deepEqual(blanks.map((blank) => blank.path), [["element", 1, "value"], ["bid_limit", "minimum"]]);
  assert.equal(blanks[0].label, "Demurrage · value");
  const changed = setTerm(terms, ["bid_limit", "minimum"], "28.50");
  assert.equal((changed.bid_limit as Record<string, unknown>).minimum, "28.50");
  assert.equal(terms.bid_limit.minimum, "", "the stored terms are not changed");
  const body = withContractTerm({ terminal: { name: "x", hub: "TTF" }, slot: { first_day: "", last_day: "", quantity: "1", unit: "GWh" }, auction: { format: "", closes_at: "", time_zone: "", quotation: "per_mwh" }, owner: { name: "o" }, offer: { kind: "none" } }, terms, ["element", 1, "value"], " 40000 ");
  const element = (body.contract?.element as Record<string, unknown>[])[1];
  assert.equal(element.value, "40000");
  assert.deepEqual((body.contract?.remuneration as { fixed: { amount: unknown }[] }).fixed[0].amount, { value: "0.10", by: "a", at: "x" });
});

test("the send-out is entered as MWh per day with the terminal's limits, and kept on a change", () => {
  assert.deepEqual(slotDays("2027-01-30", "2027-02-02"), ["2027-01-30", "2027-01-31", "2027-02-01", "2027-02-02"]);
  assert.deepEqual(slotDays("2027-01-02", "2027-01-01"), []);
  const inputs = {
    schema: 2,
    title: "Northbay slot",
    terminal: { terminal_id: "northbay-terminal", name: "Northbay", hub: "TTF", by_hand: false },
    slot: { first_day: "2027-01-10", last_day: "2027-01-11", quantity: "500", unit: "GWh", factor: null, factor_source: null },
    auction: { format: "sealed_bid", opens_at: null, closes_at: "2026-12-02T16:00:00Z", time_zone: "Europe/Amsterdam", quotation: "per_mwh" as const, level: null, level_history: [], notice_key: null, link: null },
    owner: { counterparty_id: null, name: "Owner", by_hand: true },
    offer: { kind: "none" as const, tolerance_pct: "5", expires_at: null },
    profile: { weights: ["250000", "250000"], mwh: ["250000", "250000"], limits: { max_mwh_d: { value: "300000", by: "a", at: "x" } } },
    delay_days: 0,
    costs: {},
    prices: {},
    fx: null,
    rate_pct: null,
  } satisfies RegasCaseInputsDTO;
  const body = bodyFromInputs(inputs, 2);
  assert.deepEqual(body.profile, { mwh: ["250000", "250000"], limits: { max_mwh_d: "300000" } });
  assert.equal(body.contract, undefined, "an unchanged contract is kept by the server");
  assert.deepEqual(withProfile(body, [" 200000", "300000 "], "100000", "").profile, { mwh: ["200000", "300000"], limits: { min_mwh_d: "100000" } });
});

test("a case from a template sends the template's key, and an agency case buys no cargo", () => {
  const draft = { ...emptyDraft(undefined), book_id: "desk-a", terminal_name: "Northbay", first_day: "2027-01-10", last_day: "2027-01-13", quantity: "1000", closes_local: "2026-12-02T17:00", owner_name: "Owner", contract_template: "agency_fixed_fee", kind: "none" as const };
  assert.deepEqual(draftGaps(draft), []);
  const body = draftToBody(draft);
  assert.deepEqual(body.contract, { template: "agency_fixed_fee" });
  assert.deepEqual(body.offer, { kind: "none", tolerance_pct: "5" });
  assert.equal(draftToBody({ ...draft, contract_template: "" }).contract, undefined);
});

test("the fee column and the owner statement follow the server's terms, not the role's label", () => {
  const fee = { paid_by: "owner" as const, fixed: [], share: null, floor: null, cap: null };
  // Labelled agency, but the desk buys the cargo and earns nothing: no fee, no owner statement.
  assert.equal(paysRemuneration({ purchase: true, remuneration: null }), false);
  assert.equal(hasOwnerStatement({ purchase: true, remuneration: null }), false);
  // A contract with its own role word that pays the desk: fee column and owner statement.
  assert.equal(paysRemuneration({ purchase: true, remuneration: fee }), true);
  assert.equal(hasOwnerStatement({ purchase: true, remuneration: fee }), true);
  // The desk does not buy the cargo: the owner's statement is written even with no fee.
  assert.equal(hasOwnerStatement({ purchase: false, remuneration: null }), true);
  assert.equal(hasOwnerStatement(null), false);
  const section = read("../src/components/RegasContractSection.tsx");
  assert.ok(!section.includes('role === "agency"'), "no decision on the role's label");
});

test("a contract role the desk wrote itself reads as words, a known one as its translation", () => {
  const known: Record<string, string> = { "regas.contract.role.agency": "agency (the desk acts for the cargo owner)" };
  const t = (key: string, options?: Record<string, unknown>) => known[key] ?? String(options?.defaultValue ?? key);
  assert.equal(contractRoleLabel("agency", t), "agency (the desk acts for the cargo owner)");
  assert.equal(contractRoleLabel("tolling_agent", t), "tolling agent");
  assert.equal(contractRoleLabel("", t), "");
});

test("every sensitivity the server sends has words in both languages, a day early included", () => {
  const en = JSON.parse(read("../src/i18n/en.json")) as Record<string, string>;
  const zh = JSON.parse(read("../src/i18n/zh.json")) as Record<string, string>;
  for (const key of ["price", "delay", "early", "losses", "fx"]) {
    assert.ok(en[`regas.sens.${key}`] && zh[`regas.sens.${key}`], key);
  }
  for (const key of ["timing_window", "window_late_one", "window_late_other", "window_early_one", "window_early_other"]) {
    assert.ok(en[`regas.contract.${key}`] && zh[`regas.contract.${key}`], key);
  }
});

test("a late ship moving send-out past the slot's last day is said, with how many days", () => {
  const timing = {
    planned_day: "2027-01-10", tolerance_days: 7, delay_days: 2, slot_cost: null,
    per_day_late: { max_bid: null, desk: null, owner: null }, per_day_early: { max_bid: null, desk: null, owner: null },
    window: { first_day: "2027-01-10", last_day: "2027-01-13" }, late_leaves_window: true, early_leaves_window: false,
    rows: [{ offset: 2, computed: true, first_day: "2027-01-12", max_bid: null, desk: null, owner: null, outside_window_days: 2 }],
  };
  assert.deepEqual(windowMove(timing), { count: 2, late: true, offset: 2, edge: "2027-01-13" });
  assert.equal(windowMove({ ...timing, delay_days: -1, rows: [{ ...timing.rows[0], offset: -1, outside_window_days: 1 }] })?.edge, "2027-01-10");
  assert.equal(windowMove({ ...timing, delay_days: 0 }), null);
  assert.equal(windowMove(null), null);
});

test("deadlines are shown in the auction's own zone, named by the event's date, never in UTC", () => {
  const now = Date.parse("2026-12-03T09:00:00Z");
  assert.equal(deadlineInZone("2026-12-03T11:02:00Z", "Europe/London", "en", now)?.text, "3 Dec 2026 11:02 GMT");
  assert.equal(deadlineInZone("2027-07-01T10:00:00Z", "Europe/London", "en", now)?.text, "1 Jul 2027 11:00 BST");
  assert.equal(deadlineInZone("2026-12-02T16:00:00Z", "Europe/Amsterdam", "en", now)?.text, "2 Dec 2026 17:00 CET");
  assert.equal(deadlineInZone("2027-07-01T07:30:00Z", "Europe/Amsterdam", "en", now)?.text, "1 Jul 2027 09:30 CEST");
  // The UTC instant stays in the tooltip.
  assert.match(deadlineInZone("2026-12-03T11:02:00Z", "Europe/London", "en", now)?.title ?? "", /2026-12-03 11:02:00 UTC/);
  // A zone the runtime does not know falls back to UTC, named so.
  assert.equal(deadlineInZone("2026-12-03T11:02:00Z", "Not/AZone", "en", now)?.text, "3 Dec 2026 11:02 UTC");
  assert.equal(deadlineInZone(null, "Europe/London", "en", now), null);
  const panel = read("../src/components/RegasAuctionPanel.tsx");
  assert.ok(!/<Instant value=\{item\.(auction_closes_at_utc|offer_expires_at_utc)\}/.test(panel), "deadlines are not shown in the reader's zone");
  assert.ok(panel.includes("zoned(item.auction_closes_at_utc)") && panel.includes("zoned(item.offer_expires_at_utc)"));
  assert.ok(panel.includes('deadlineBadge("close", item.auction_closes_at_utc'), "the countdown stays, and says what happened once passed");
});

test("a hand-entered hub price goes back with the quotation it was typed in", () => {
  const inputs = {
    schema: 2,
    title: "Northbay slot",
    terminal: { terminal_id: "northbay-terminal", name: "Northbay", hub: "TTF", by_hand: false },
    slot: { first_day: "2027-01-10", last_day: "2027-01-11", quantity: "500", unit: "GWh", factor: null, factor_source: null },
    auction: { format: "sealed_bid", opens_at: null, closes_at: "2026-12-02T16:00:00Z", time_zone: "Europe/Amsterdam", quotation: "per_mwh" as const, level: null, level_history: [], notice_key: null, link: null },
    owner: { counterparty_id: null, name: "Owner", by_hand: true },
    offer: { kind: "none" as const, tolerance_pct: "5", expires_at: null },
    profile: { weights: null },
    delay_days: 0,
    costs: {},
    prices: { HH: { all: { value: "3.00", by: "a", at: "x" }, unit: "USD/MMBtu" }, TTF: { all: { value: "30.60", by: "a", at: "x" } } },
    fx: null,
    rate_pct: null,
  } satisfies RegasCaseInputsDTO;
  const body = bodyFromInputs(inputs, 3);
  assert.deepEqual(body.prices, { HH: { unit: "USD/MMBtu", all: "3.00" }, TTF: { all: "30.60" } });
});

test("the answer names reference prices, never a maximum bid, and a stop reads its explanation", () => {
  // The main figure: the price at the desk's target margin, or the contract's own limit when the
  // contract measures the slot price against the cargo owner's minimum.
  const desk = { contract: { bid_limit: { measured_against: "desk" } } } as unknown as Parameters<typeof referenceLabelKey>[0];
  const owner = { contract: { bid_limit: { measured_against: "owner" } } } as unknown as Parameters<typeof referenceLabelKey>[0];
  assert.equal(referenceLabelKey(desk), "regas.answer.bid_at_most");
  assert.equal(referenceLabelKey({}), "regas.answer.bid_at_most");
  assert.equal(referenceLabelKey(owner), "regas.answer.contract_limit");
  const en = JSON.parse(read("../src/i18n/en.json")) as Record<string, string>;
  const zh = JSON.parse(read("../src/i18n/zh.json")) as Record<string, string>;
  assert.equal(en["regas.answer.bid_at_most"], "Price at target margin");
  assert.equal(zh["regas.answer.bid_at_most"], "目标利润下的价位");
  assert.equal(en["regas.answer.break_even_slot"], "Break-even slot price");
  assert.equal(zh["regas.answer.break_even_slot"], "盈亏平衡价位");
  assert.equal(en["regas.answer.contract_limit"], "Slot price limit under the contract");
  for (const [key, value] of Object.entries(en).filter(([key]) => key.startsWith("regas."))) {
    assert.doesNotMatch(value, /maximum bid|bid at most|max bid|most to bid/i, key);
  }
  for (const [key, value] of Object.entries(zh).filter(([key]) => key.startsWith("regas."))) {
    assert.doesNotMatch(value, /最高出价|出价上限/, key);
  }
  // Stop with no reference slot price: the explanation is the headline, not "–".
  const question = { key: "minimum_unreachable", text: "Stop: at no slot price does the desk net the minimum.", options: [] };
  assert.equal(stopHeadline({ computed: true, max_bid_quoted: undefined, question }), question.text);
  assert.equal(stopHeadline({ computed: true, max_bid_quoted: "0.8147", question: null }), null);
  assert.equal(stopHeadline({ computed: false, max_bid_quoted: undefined, question }), null);
  const panel = read("../src/components/RegasAuctionPanel.tsx");
  assert.ok(panel.includes("stopHeadline(answer) !== null"), "the stop explanation replaces the empty figure");
  assert.ok(panel.includes("answer.break_even_slot_quoted"), "the break-even slot price is shown when given");
});
