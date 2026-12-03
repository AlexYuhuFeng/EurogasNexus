/**
 * The web client design's additions to the design system (revision 2): countdown, value marks,
 * drawer, step sequence, toast, decision item, board row and the command bar shell. The pure
 * parts are tested directly with a pinned clock; the components are rendered through the
 * project's Vite pipeline and checked for their semantics and class names.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test, { after } from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { clockText, countdown, countdownTone, leftText } from "../src/components/ui/countdownModel.ts";
import { currentToast, dismissToast, showToast, subscribeToast } from "../src/components/ui/toastStore.ts";
import { closeApiStoreHarness, loadApiStore } from "./support/apiStoreHarness.ts";

after(closeApiStoreHarness);

type Ui = typeof import("../src/components/ui/index.ts");
const h = React.createElement;
const render = (element: React.ReactElement) => renderToStaticMarkup(element);

async function ui(): Promise<Ui> {
  const { load } = await loadApiStore();
  return load<Ui>("/src/components/ui/index.ts");
}

/** 3 Dec 2026 12:22 CET (11:22 UTC), a Thursday. */
const NOW = Date.parse("2026-12-03T11:22:00Z");

test("countdown: neutral over an hour, watch under an hour, breach under ten minutes", () => {
  assert.equal(countdownTone(61), "neutral");
  assert.equal(countdownTone(60), "neutral");
  assert.equal(countdownTone(59), "watch");
  assert.equal(countdownTone(10), "watch");
  assert.equal(countdownTone(9), "breach");
  assert.equal(countdownTone(0), "breach");
});

test("countdown: desk words for the time left, minute resolution", () => {
  assert.equal(leftText(0), "under 1 min");
  assert.equal(leftText(38), "38 min");
  assert.equal(leftText(60), "1 h");
  assert.equal(leftText(158), "2 h 38 min");
  assert.equal(leftText(3 * 1440 + 4 * 60 + 12), "3 d 4 h");
  assert.equal(leftText(2 * 1440), "2 d");
});

test("countdown: the clock time in the market's zone, today, this week, beyond", () => {
  assert.equal(clockText(Date.parse("2026-12-03T14:00:00Z"), NOW), "15:00 CET");
  assert.equal(clockText(Date.parse("2026-12-04T10:00:00Z"), NOW), "Fri 11:00 CET");
  assert.equal(clockText(Date.parse("2026-12-15T10:00:00Z"), NOW), "15 Dec 11:00 CET");
});

test("countdown: the headline is the count inside three hours, else the clock or the day", () => {
  const soon = countdown("2026-12-03T12:00:00Z", NOW);
  assert.ok(soon);
  assert.equal(soon.left, "38 min");
  assert.equal(soon.headline, "38 min");
  assert.equal(soon.at, "13:00 CET");
  assert.equal(soon.tone, "watch");
  assert.equal(soon.past, false);

  const later = countdown("2026-12-03T16:00:00Z", NOW);
  assert.equal(later?.headline, "17:00");
  assert.equal(later?.tone, "neutral");
  assert.equal(countdown("2026-12-05T10:00:00Z", NOW)?.headline, "Sat 11:00");
  assert.equal(countdown("2026-12-20T10:00:00Z", NOW)?.headline, "20 Dec");
});

test("countdown: past the time there is no negative count, and bad input gives nothing", () => {
  const past = countdown("2026-12-03T11:00:00Z", NOW);
  assert.ok(past);
  assert.equal(past.past, true);
  assert.equal(past.left, null);
  assert.equal(past.tone, "neutral");
  assert.ok(past.minutes < 0);
  assert.equal(countdown(null, NOW), null);
  assert.equal(countdown("", NOW), null);
  assert.equal(countdown("not a time", NOW), null);
});

test("toast: one at a time, a newer one replaces it, gone after its time", async () => {
  const seen: Array<string | null> = [];
  const stop = subscribeToast((toast) => seen.push(toast?.text ?? null));
  const first = showToast("Copied 12 rows", 20);
  showToast("Saved", 20);
  assert.equal(currentToast()?.text, "Saved");
  dismissToast(first);
  assert.equal(currentToast()?.text, "Saved", "dismissing an older toast leaves the newer one");
  await new Promise((resolve) => setTimeout(resolve, 40));
  assert.equal(currentToast(), null);
  stop();
  assert.deepEqual(seen, ["Copied 12 rows", "Saved", null]);
});

test("Countdown renders label, count and clock with its tone; past says what happened", async () => {
  const { Countdown } = await ui();
  const html = render(h(Countdown, { label: "Gate closes", target: "2026-12-03T11:30:00Z", nowMs: NOW }));
  assert.match(html, /class="nx-cd nx-cd-breach"/);
  assert.match(html, /<span>Gate closes<\/span><strong>8 min<\/strong><em>12:30 CET<\/em>/);
  const past = render(h(Countdown, { label: "Gate", target: "2026-12-03T11:00:00Z", nowMs: NOW, pastText: "Closed 12:00" }));
  assert.match(past, /<strong>Closed 12:00<\/strong>/);
  assert.doesNotMatch(past, /<em>/);
  assert.equal(render(h(Countdown, { target: null, nowMs: NOW })), "");
});

test("value marks: one class per mark, no source in words", async () => {
  const { ValueMark, NoSource } = await ui();
  assert.match(render(h(ValueMark, { kind: "ref" }, "ref 2 Dec")), /class="nx-mark nx-mark-ref" data-mark="ref">ref 2 Dec</);
  assert.match(render(h(ValueMark, { kind: "hand" })), /data-mark="hand">nx\.mark\.hand</);
  assert.match(render(h(NoSource, {})), /class="nx-nosrc" data-mark="no-source"/);
});

test("drawer: closed renders nothing; open is a labelled, non-modal region with a close button", async () => {
  const { Drawer } = await ui();
  assert.equal(render(h(Drawer, { open: false, title: "NBP Jan", onClose: () => undefined }, "body")), "");
  const html = render(h(Drawer, { open: true, title: "NBP Jan", meta: "p/th · ICE", size: "lg", onClose: () => undefined, footer: "Source: ICE" }, "body"));
  assert.match(html, /<aside[^>]*class="nx-drawer nx-drawer-lg"/);
  assert.match(html, /role="complementary"/);
  assert.match(html, /aria-labelledby="([^"]+)"[\s\S]*<h2 id="\1">NBP Jan<\/h2>/);
  assert.match(html, /aria-label="nx\.drawer\.close"/);
  assert.match(html, /<footer class="nx-drawer-foot">Source: ICE<\/footer>/);
  assert.doesNotMatch(html, /aria-modal/);
});

test("step sequence: states as classes, the current step marked, a locked step cannot open", async () => {
  const { StepSequence } = await ui();
  const html = render(
    h(StepSequence, {
      label: "Case",
      onSelect: () => undefined,
      steps: [
        { id: "quote", title: "Quote", state: "done", detail: "14:02" },
        { id: "netback", title: "Netback", state: "now" },
        { id: "outcome", title: "Outcome", state: "locked", detail: "after the result" },
      ],
    }),
  );
  assert.match(html, /<ol class="nx-steps" aria-label="Case">/);
  assert.match(html, /class="nx-step nx-step-done" data-step="quote"/);
  assert.match(html, /aria-current="step"/);
  assert.match(html, /data-step="outcome" data-state="locked"><button type="button" class="nx-step-button" disabled=""/);
});

test("board row, decision item and command bar shell carry the design's structure", async () => {
  const { BoardRow, DecisionItem, CommandBarShell, ToastHost } = await ui();
  const row = render(h(BoardRow, { columns: "58px 1fr", selected: true, onSelect: () => undefined, rowKey: "DA" }, h("span", null, "DA")));
  assert.match(row, /class="nx-board-row nx-board-row-selected" style="grid-template-columns:58px 1fr" role="option" aria-selected="true" data-row="DA"/);
  const dec = render(h(DecisionItem, { what: "NBP over TTF", figure: "net 0.41", side: "38 min", onOpen: () => undefined }));
  assert.match(dec, /<button type="button" class="nx-dec nx-dec-button"/);
  const cmd = render(
    h(CommandBarShell, {
      input: h("input", { "aria-label": "Search" }),
      listId: "cmd",
      activeId: "a",
      sections: [{ id: "go", title: "Go to", rows: [{ id: "a", label: "Opportunities", where: "1" }] }],
      footer: "Enter open",
    }),
  );
  assert.match(cmd, /class="nx-cmd"/);
  assert.match(cmd, /id="cmd-a" class="nx-cmd-row" role="option" aria-selected="true"/);
  assert.match(render(h(ToastHost)), /role="status" aria-live="polite"/);
});

test("the additions use tokens only and every native select shares one look", () => {
  const css = readFileSync(new URL("../src/components/ui/nx.css", import.meta.url), "utf8");
  assert.match(css, /@layer ds-components/);
  assert.match(css, /select:not\(\.ds-select\)/);
  assert.doesNotMatch(css, /#[0-9a-f]{3,8}\b/i);
  const tokens = readFileSync(new URL("../src/styles/tokens.css", import.meta.url), "utf8");
  for (const token of ["--ds-row-board", "--ds-topbar-height", "--ds-strip-height", "--ds-drawer-md", "--ds-drawer-lg"]) {
    assert.match(tokens, new RegExp(`${token}:`), token);
  }
  const spreads = readFileSync(new URL("../src/styles/spreads.css", import.meta.url), "utf8");
  assert.doesNotMatch(spreads, /--ds-pnl-/, "no undefined profit/loss tokens");
});
