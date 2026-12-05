// Review item 1: a nomination time is the hub's clock (UK at NBP, CET/CEST on the continent),
// prefilled, parsed, labelled and shown so, whatever the browser's own zone. The process runs in
// a zone that is neither (New York), so a reading on the browser's clock would fail here.
process.env.TZ = "America/New_York";

import assert from "node:assert/strict";
import test from "node:test";

import { nominationReadiness, nominationRequest, parsedInstant } from "../src/app/model/optimizationAssessmentModel.ts";
import { localDateTime, nominationDraftFrom, nominationZone, nominationZoneLabel, type PlanningInputsDTO, zonedWall } from "../src/app/model/planningPrefill.ts";

function inputs(gasDay: string, hub: string): PlanningInputsDTO {
  return {
    gas_day: gasDay,
    contracts: [{ contract_id: "c1", name: "Supply", hub, dcq_mwh: 1000, acq_mwh: 365000, delivery_start: "2026-01-01", delivery_end: "2027-01-01", nomination_tolerance_pct: 5, nominated_mwh: null }],
    windows: { basis: "assumption", windows: [{ window_id: "w1", name: "nomination", opens_at: "12:00", closes_at: "13:00", maximum_change_mwh: null, source: "network code" }] },
    storage: [],
  };
}

test("the process zone is not the hub's (the test would pass by accident in UTC)", () => {
  assert.notEqual(new Date("2026-06-15T12:00:00Z").getTimezoneOffset(), 0);
});

test("a BST gas day at NBP: the window and the instruction are on UK time, read back to UTC", () => {
  const draft = nominationDraftFrom(inputs("2026-06-15", "NBP"), "c1");
  assert.ok(draft);
  assert.equal(draft.timeZone, "Europe/London");
  assert.deepEqual([draft.windows[0].opensAt, draft.windows[0].closesAt], ["13:00", "14:00"]);
  assert.equal(draft.instructions[0].submittedAt, "2026-06-15T13:00");
  assert.equal(parsedInstant(draft.instructions[0].submittedAt, draft.timeZone), "2026-06-15T12:00:00.000Z");
  assert.equal(nominationReadiness(draft).canRun, true);
  const body = nominationRequest(draft);
  assert.equal(body?.windows[0].opens_at, "12:00:00");
  assert.equal(body?.windows[0].closes_at, "13:00:00");
  assert.equal(body?.instructions[0].submitted_at, "2026-06-15T12:00:00.000Z");
  assert.equal(nominationZoneLabel("2026-06-15", draft.timeZone), "UK");
});

test("a CEST gas day at TTF: two hours ahead of UTC, labelled CEST; a CET day one hour", () => {
  const draft = nominationDraftFrom(inputs("2026-07-01", "TTF"), "c1");
  assert.ok(draft);
  assert.equal(draft.timeZone, "Europe/Berlin");
  assert.equal(draft.windows[0].opensAt, "14:00");
  assert.equal(draft.instructions[0].submittedAt, "2026-07-01T14:00");
  assert.equal(nominationRequest(draft)?.instructions[0].submitted_at, "2026-07-01T12:00:00.000Z");
  assert.equal(nominationRequest(draft)?.windows[0].opens_at, "12:00:00");
  assert.equal(nominationZoneLabel("2026-07-01", "Europe/Berlin"), "CEST");
  assert.equal(nominationZoneLabel("2026-12-04", "Europe/Berlin"), "CET");
  assert.equal(localDateTime("2026-12-04", "12:00", "Europe/Berlin"), "2026-12-04T13:00");
  // The decision's UTC instant is shown on the hub's clock.
  assert.equal(zonedWall(Date.parse("2026-07-01T12:00:00Z"), "Europe/Berlin"), "2026-07-01T14:00");
  assert.equal(nominationZone("NBP"), "Europe/London");
  assert.equal(nominationZone(null), "Europe/Berlin");
});

test("the Operations line's quantity becomes the instruction's requested quantity", () => {
  const draft = nominationDraftFrom(inputs("2026-12-04", "NBP"), "c1", 617.1);
  assert.equal(draft?.instructions[0].requestedQuantity, "617.1");
});
