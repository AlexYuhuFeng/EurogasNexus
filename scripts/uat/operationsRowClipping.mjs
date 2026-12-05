// Operations rows are never cut in half at desktop widths (web client stage 2, review round 3, R1).
//
// At 1440, 1920 and 2560 every row of the flows table (balance foot included), the instruction
// sheet list and the capacity table is either wholly inside each scrolling or clipping ancestor
// (up to the screen) or wholly outside it ("N more" hides the rest; it never shows half a row).
// Rows scrolled out of the window are fine: the page scrolls. With the sheet open, each gas-day
// and cut-off cell of the sheet document stands on one line.

export const OPERATIONS_CLIP_VIEWPORTS = [
  { width: 1440, height: 900 },
  { width: 1920, height: 1080 },
  { width: 2560, height: 1440 },
];

/** Read in the page: rows partly cut by a clipping ancestor. Serialised by Playwright. */
export function readClippedOperationsRows() {
  const screen = document.querySelector("[data-ops-screen]");
  if (!screen) return { present: false, rows: 0, clipped: [], wrapped: [] };
  const rows = [...new Set([
    ...screen.querySelectorAll('[data-ops-panel="flows"] tbody tr, [data-ops-panel="flows"] tfoot tr, [data-ops-balance-foot] tr'),
    ...screen.querySelectorAll('[data-ops-panel="sheet"] [data-ops-sheet] > li'),
    ...screen.querySelectorAll('[data-ops-panel="capacity"] tbody tr'),
  ])];
  const clipped = [];
  const EPS = 1.5;
  for (const row of rows) {
    const box = row.getBoundingClientRect();
    if (box.height < 1) continue;
    for (let el = row.parentElement; el && el !== document.body && el !== document.documentElement; el = el.parentElement) {
      const style = getComputedStyle(el);
      const clips = style.overflowY !== "visible" || style.overflowX !== "visible";
      if (clips) {
        const edge = el.getBoundingClientRect();
        const top = edge.top + el.clientTop;
        const bottom = top + el.clientHeight;
        const outside = box.bottom <= top + EPS || box.top >= bottom - EPS;
        const inside = box.top >= top - EPS && box.bottom <= bottom + EPS;
        if (!outside && !inside) {
          const panel = row.closest("[data-ops-panel]")?.getAttribute("data-ops-panel") ?? "?";
          clipped.push(`${panel}: "${(row.textContent ?? "").trim().slice(0, 40)}" (${Math.round(box.top)}–${Math.round(box.bottom)} in ${Math.round(top)}–${Math.round(bottom)} of ${el.className || el.tagName})`);
          break;
        }
      }
      if (el === screen) break;
    }
  }
  const wrapped = [];
  for (const cell of document.querySelectorAll("[data-ops-sheet-doc] td.ops-nowrap")) {
    const range = document.createRange();
    range.selectNodeContents(cell);
    const lines = new Set([...range.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top)));
    if (lines.size > 1) wrapped.push((cell.textContent ?? "").trim().slice(0, 40));
  }
  return { present: true, rows: rows.length, clipped: clipped.slice(0, 5), wrapped: wrapped.slice(0, 5) };
}

/**
 * operationsRowClippingCheck: opens Operations at each desktop width and fails on any row the
 * screen cuts in half, then opens the sheet and fails on a wrapped gas-day or cut-off cell.
 */
export async function operationsRowClippingCheck(page, { base, recordFailure, failures }) {
  const scope = "market/operations-row-clipping";
  const viewport = page.viewportSize();
  try {
    for (const size of OPERATIONS_CLIP_VIEWPORTS) {
      await page.setViewportSize(size);
      for (const open of ["", "&ops_open=sheet"]) {
        await page.goto(`${base}/?workspace=market&task=operations${open}`, { waitUntil: "domcontentloaded" });
        await page.locator("[data-ops-screen]").waitFor({ state: "visible", timeout: 30_000 });
        await page.waitForFunction(() => document.querySelector("[data-ops-screen]")?.getAttribute("data-state") !== "loading", null, { timeout: 45_000 });
        if (open) await page.locator("[data-ops-sheet-doc]").waitFor({ state: "visible", timeout: 10_000 }).catch(() => undefined);
        await page.waitForTimeout(600);
        const found = await page.evaluate(readClippedOperationsRows);
        const at = `${size.width}px${open ? " (sheet open)" : ""}`;
        if (!found.present) recordFailure(failures, scope, `${at}: no Operations screen`);
        for (const row of found.clipped) recordFailure(failures, scope, `${at}: a row cut in half: ${row}`);
        for (const cell of found.wrapped) recordFailure(failures, scope, `${at}: a sheet cell wraps: ${cell}`);
      }
    }
  } catch (error) {
    recordFailure(failures, scope, error);
  } finally {
    if (viewport) await page.setViewportSize(viewport).catch(() => undefined);
  }
}
