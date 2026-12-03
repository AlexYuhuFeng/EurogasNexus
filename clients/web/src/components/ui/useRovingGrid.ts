import { useEffect, type RefObject } from "react";

import { rovingNext } from "./rovingGrid";

/**
 * Makes the buttons matching `selector` inside `ref` one tab stop with arrow-key movement
 * (B11). Rows are the table's body rows; the stop is the chosen button, else the first.
 * `version` re-applies the tab stops when the buttons change.
 */
export function useRovingGrid(ref: RefObject<HTMLElement | null>, selector: string, version: unknown): void {
  useEffect(() => {
    const root = ref.current;
    if (!root) return;
    const grid = () => {
      const rows = [...root.querySelectorAll<HTMLTableRowElement>("tbody tr")]
        .map((row) => [...row.querySelectorAll<HTMLElement>(selector)])
        .filter((buttons) => buttons.length > 0);
      return rows;
    };
    const rows = grid();
    const all = rows.flat();
    const current = all.find((button) => button.getAttribute("aria-pressed") === "true") ?? all.find((button) => button.tabIndex === 0 && button.dataset.roving === "stop") ?? all[0];
    for (const button of all) {
      button.tabIndex = button === current ? 0 : -1;
      button.dataset.roving = button === current ? "stop" : "";
    }
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (!target || !target.matches(selector)) return;
      const table = grid();
      const row = table.findIndex((buttons) => buttons.includes(target));
      if (row < 0) return;
      const next = rovingNext(table.map((buttons) => buttons.length), { row, col: table[row].indexOf(target) }, event.key);
      if (!next) return;
      event.preventDefault();
      const button = table[next.row]?.[next.col];
      if (!button) return;
      for (const other of table.flat()) {
        other.tabIndex = -1;
        other.dataset.roving = "";
      }
      button.tabIndex = 0;
      button.dataset.roving = "stop";
      button.focus();
    };
    root.addEventListener("keydown", onKey);
    return () => root.removeEventListener("keydown", onKey);
  }, [ref, selector, version]);
}
