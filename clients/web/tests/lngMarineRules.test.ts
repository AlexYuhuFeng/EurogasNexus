/**
 * The marine-rules form on the LNG terminal tariff register: the request it builds, why a
 * review is unavailable, the per-terminal grouping, and that it lives on the register (rule 9)
 * with a string for every word in English and Chinese. Terminals, documents and figures are
 * invented (AGENTS.md rule 20).
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import type { LngMilpMarineRulesDTO, LngMilpMarineRulesRegisterDTO } from "../src/api/quantApi.ts";
import {
  buildMarineRulesBody,
  EMPTY_FORM,
  groupByTerminal,
  reviewAvailability,
  type MarineRulesForm,
} from "../src/app/model/lngMarineRules.ts";

const TODAY = "2026-12-19";

function form(over: Partial<MarineRulesForm> = {}): MarineRulesForm {
  return {
    ...EMPTY_FORM,
    terminalId: "invented-terminal",
    windowKind: "tidal",
    tidalHours: "2",
    slotDays: "1,5",
    windKn: "30",
    documentTitle: "Invented access code (synthetic)",
    documentUrl: "https://example.invalid/code.pdf",
    reviewDueOn: "2027-06-01",
    ...over,
  };
}

function rule(over: Partial<LngMilpMarineRulesDTO> = {}): LngMilpMarineRulesDTO {
  return {
    rule_id: "r1", terminal_id: "invented-terminal", slot_days: 1.5, tides_per_slot: null,
    window_kind: "tidal", tidal_hours_around_high_water: 2, wind_limit_kn: 30, wave_limit_hs_m: null,
    visibility_limit_m: null, document_title: "Invented access code (synthetic)",
    document_url: "https://example.invalid/code.pdf", document_issued_on: null, effective_from: null,
    note: "", berth_latitude: null, berth_longitude: null, position_source_title: null,
    position_source_url: null, position_source_date: null, review_due_on: "2027-06-01",
    review_overdue: false, review_status: "CANDIDATE", recorded_by: "p-a",
    recorded_at_utc: "2026-12-18T09:00:00+00:00", reviewed_by: null, reviewed_at_utc: null,
    entry: "kept by hand", operator: null, in_force: false, position_in_use: false, ...over,
  };
}

test("a complete form builds the body the server takes, blanks as null and a decimal comma read", () => {
  const { body, problems } = buildMarineRulesBody(form(), TODAY);
  assert.deepEqual(problems, []);
  assert.equal(body?.window_kind, "tidal");
  assert.equal(body?.slot_days, 1.5);
  assert.equal(body?.wave_limit_hs_m, null);
  assert.equal(body?.tides_per_slot, null);
  assert.equal(body?.berth_latitude, undefined, "no position unless one is given");
  assert.equal(body?.review_due_on, "2027-06-01");
});

test("what the server would refuse is caught first, field by field", () => {
  const cases: Array<[Partial<MarineRulesForm>, string, string]> = [
    [{ terminalId: "" }, "terminalId", "required"],
    [{ windowKind: "" }, "windowKind", "required"],
    [{ windKn: "400" }, "windKn", "range"],
    [{ windKn: "strong" }, "windKn", "number"],
    [{ tidesPerSlot: "2.5" }, "tidesPerSlot", "whole"],
    [{ windowKind: "daylight" }, "tidalHours", "tidal_only"],
    [{ documentUrl: "ftp://x" }, "documentUrl", "url"],
    [{ documentTitle: " " }, "documentTitle", "required"],
    [{ reviewDueOn: TODAY }, "reviewDueOn", "review_due"],
    [{ reviewDueOn: "2029-01-01" }, "reviewDueOn", "review_due"],
    [{ reviewDueOn: "" }, "reviewDueOn", "required"],
    [{ effectiveFrom: "next spring" }, "effectiveFrom", "date"],
  ];
  for (const [over, field, code] of cases) {
    const { body, problems } = buildMarineRulesBody(form(over), TODAY);
    assert.equal(body, null, JSON.stringify(over));
    assert.ok(problems.some((p) => p.field === field && p.code === code), `${field} ${code}`);
  }
});

test("the berth position is both coordinates with the publication it came from, or nothing", () => {
  const position = {
    berthLatitude: "51.5", berthLongitude: "3.5", positionTitle: "Invented port notice (synthetic)",
    positionUrl: "https://example.invalid/notice.pdf", positionDate: "2026-11-03",
  };
  const ok = buildMarineRulesBody(form(position), TODAY);
  assert.deepEqual(ok.problems, []);
  assert.equal(ok.body?.berth_latitude, 51.5);
  assert.equal(ok.body?.position_source_date, "2026-11-03");
  const lonOnly = buildMarineRulesBody(form({ ...position, berthLatitude: "" }), TODAY);
  assert.ok(lonOnly.problems.some((p) => p.code === "position_pair"));
  const noSource = buildMarineRulesBody(form({ ...position, positionTitle: "", positionUrl: "" }), TODAY);
  assert.deepEqual(noSource.problems.map((p) => p.field).sort(), ["positionTitle", "positionUrl"]);
  const future = buildMarineRulesBody(form({ ...position, positionDate: "2027-01-01" }), TODAY);
  assert.ok(future.problems.some((p) => p.field === "positionDate"));
  const orphan = buildMarineRulesBody(form({ positionTitle: "Invented" }), TODAY);
  assert.ok(orphan.problems.some((p) => p.code === "position_source_orphan"));
  assert.ok(buildMarineRulesBody(form({ ...position, berthLatitude: "95" }), TODAY).problems.length > 0);
});

test("the review button says why it is unavailable instead of failing: your own entry, or no permission", () => {
  const ops = ["source.run"];
  assert.equal(reviewAvailability(rule(), "p-b", ops), "can_review");
  assert.equal(reviewAvailability(rule(), "p-a", ops), "own_entry");
  assert.equal(reviewAvailability(rule(), "p-b", ["source.read"]), "no_permission");
  assert.equal(reviewAvailability(rule({ review_status: "REVIEWED" }), "p-a", ops), "reviewed");
  assert.equal(reviewAvailability(rule(), null, ops), "can_review", "the server still decides");
});

test("the register is listed per terminal: in force, candidates, earlier versions, and terminals without rules", () => {
  const view: LngMilpMarineRulesRegisterDTO = {
    note: "kept by hand",
    terminals: [
      { terminal_id: "invented-terminal", name: "Invented B", operator: null },
      { terminal_id: "another-invented", name: "Invented A", operator: null },
      { terminal_id: "third-invented", name: "Invented C", operator: null },
    ],
    rules: [
      rule({ rule_id: "old", review_status: "REVIEWED", recorded_at_utc: "2026-06-01T00:00:00+00:00" }),
      rule({ rule_id: "now", review_status: "REVIEWED", in_force: true, review_overdue: true,
        recorded_at_utc: "2026-09-01T00:00:00+00:00" }),
      rule({ rule_id: "next", recorded_at_utc: "2026-12-18T00:00:00+00:00" }),
      rule({ rule_id: "a1", terminal_id: "another-invented", in_force: true }),
    ],
  };
  const { held, withoutRules } = groupByTerminal(view);
  assert.deepEqual(held.map((g) => g.terminal.name), ["Invented A", "Invented B"]);
  const b = held[1];
  assert.equal(b.inForce?.rule_id, "now");
  assert.deepEqual(b.candidates.map((r) => r.rule_id), ["next"]);
  assert.deepEqual(b.earlier.map((r) => r.rule_id), ["old"]);
  assert.equal(b.reviewOverdue, true);
  assert.equal(held[0].inForce?.review_status, "CANDIDATE", "a candidate in force is read as indicative");
  assert.deepEqual(withoutRules.map((t) => t.terminal_id), ["third-invented"]);
});

test("the form lives on the tariff register, mirrors the API permission and never fetches a document", () => {
  const panel = readFileSync(new URL("../src/components/LngTariffRegisterPanel.tsx", import.meta.url), "utf8");
  assert.match(panel, /<LngMarineRulesSection t=\{t\} \/>/, "one home: the register section, no page of its own");
  const section = readFileSync(new URL("../src/components/LngMarineRulesSection.tsx", import.meta.url), "utf8");
  assert.match(section, /permissions\.includes\("source\.run"\)/);
  assert.doesNotMatch(section, /fetch\(|axios|XMLHttpRequest/);
  assert.match(section, /reviewAvailability\(rule, principalId, permissions\)/);
});

test("every string the form uses exists in English and Chinese, with the same placeholders", () => {
  const en = JSON.parse(readFileSync(new URL("../src/i18n/en.json", import.meta.url), "utf8")) as Record<string, string>;
  const zh = JSON.parse(readFileSync(new URL("../src/i18n/zh.json", import.meta.url), "utf8")) as Record<string, string>;
  const keys = Object.keys(en).filter((k) => k.startsWith("lng_marine.") || k === "lng_tariff.dated_on"
    || k === "quant.lng_milp.weather_approach" || k === "quant.lng_milp.weather_approach_nearest"
    || k === "quant.lng_milp.weather_position_marine");
  assert.ok(keys.length > 60);
  const placeholders = (text: string) => [...text.matchAll(/\{\{(\w+)\}\}/g)].map((m) => m[1]).sort();
  for (const key of keys) {
    assert.ok(zh[key], `${key} missing in zh`);
    assert.deepEqual(placeholders(zh[key]), placeholders(en[key]), key);
  }
  const section = readFileSync(new URL("../src/components/LngMarineRulesSection.tsx", import.meta.url), "utf8");
  for (const match of section.matchAll(/t\("(lng_marine\.[\w.]+)"/g)) {
    assert.ok(en[match[1]], `${match[1]} is used but not defined`);
  }
  for (const code of ["required", "number", "whole", "range", "url", "date", "tidal_only", "position_pair",
    "position_source", "position_source_orphan", "review_due"]) {
    assert.ok(en[`lng_marine.problem.${code}`], code);
  }
  for (const kind of ["tidal", "daylight", "none_stated"]) assert.ok(en[`lng_marine.window.${kind}`], kind);
});
