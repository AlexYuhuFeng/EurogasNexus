/**
 * Stage 1 carry-overs finished in stage 2: each screen shows the basis the server sends instead of
 * a guess (limit kind and valuation time, the ladder's own columns and mark, the regas cost line's
 * provenance and the hand-price check, the spread's sign and price basis, the flow source).
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { deskLine } from "../src/app/model/deskLineModel.ts";

const here = path.dirname(fileURLToPath(import.meta.url));
const source = (relative: string): string => readFileSync(path.join(here, "..", relative), "utf8");
const en = JSON.parse(source("src/i18n/en.json")) as Record<string, string>;
const zh = JSON.parse(source("src/i18n/zh.json")) as Record<string, string>;

test("the desk line carries the limit's kind and valuation time from the server", () => {
  const today = {
    rows: [
      { key: "key_figures", tightest_limit: { kind: "credit", name: "Counterparty A", utilisation_pct: 98.5, status: "watch", limit_kind: "credit_line", valued_at: "settlement", counts: { breach: 0, watch: 1, expired: 0, shown: 1 }, simulated: true } },
      { key: "book", hubs: [] },
    ],
  } as never;
  const line = deskLine(today, null);
  assert.equal(line.mandate?.limitKind, "credit_line");
  assert.equal(line.mandate?.valuedAt, "settlement");
  // Without the fields (an older server) the kind reads "limit", never a guess, and no time is
  // invented (stage 2 review item 17: "mandate" was a guess for a credit line too).
  const older = deskLine({ rows: [{ key: "key_figures", tightest_limit: { kind: "mandate", name: "Desk", utilisation_pct: 50, status: "ok" } }, { key: "book", hubs: [] }] } as never, null);
  assert.equal(older.mandate?.limitKind, "limit");
  assert.equal(older.mandate?.valuedAt, null);
  const deskLineView = source("src/components/DeskLine.tsx");
  assert.match(deskLineView, /limitBasisText/);
  for (const key of ["deskline.limit_valued", "strip.comparison.used_limit_valued", "strip.valued_at.settlement"]) {
    assert.ok(en[key] && zh[key], key);
  }
});

test("the ladder takes its columns and unit from the API and shows when and how each row was marked", () => {
  const panel = source("src/components/PositionLadderPanel.tsx");
  assert.match(panel, /function ladderColumn\(/);
  assert.match(panel, /mark_as_of_utc/);
  assert.match(panel, /mark_kind/);
  assert.match(panel, /position\.mark_kind\./);
  assert.ok(en["position.column_title"] && zh["position.column_title"]);
});

test("each regas cost line says whether it was computed and from what; a hand price far from live is listed first", () => {
  const panel = source("src/components/RegasAuctionPanel.tsx");
  assert.match(panel, /value_is/);
  assert.match(panel, /computed_from/);
  assert.match(panel, /data-regas-hand-far/);
  assert.match(panel, /hand_price_far_from_live/);
  for (const key of ["regas.value_is.computed_per_mwh", "regas.computed_from", "regas.hand_far"]) {
    assert.ok(en[key] && zh[key], key);
  }
});

test("spreads show the server's sign and price basis; flows name their source, never a fixed operator", () => {
  const board = source("src/components/traderBoard/TraderBoardPanels.tsx");
  assert.match(board, /board\.spread\.sign_title/);
  assert.match(board, /board\.spread\.basis_short\./);
  for (const file of ["src/app/mapSceneCards.ts", "src/components/TraderDetail.tsx"]) {
    assert.doesNotMatch(source(file), /["']ENTSOG["']/, file);
  }
});
