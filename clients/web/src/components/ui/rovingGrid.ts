/**
 * A grid of buttons as one tab stop (review round 3, B11): Tab enters and leaves it once; the
 * arrow keys move between its buttons by row and column, Home/End to a row's ends, and Enter
 * or Space opens the focused one (a button's own behaviour). Pure navigation here; the hook in
 * `useRovingGrid.ts` applies it to the DOM.
 */

export interface GridPosition {
  row: number;
  col: number;
}

/** The next position for a key, or null when the key is not a grid move. Clamped at the edges. */
export function rovingNext(rowLengths: readonly number[], at: GridPosition, key: string): GridPosition | null {
  if (rowLengths.length === 0) return null;
  const clampCol = (row: number, col: number) => Math.max(0, Math.min(col, Math.max(0, (rowLengths[row] ?? 1) - 1)));
  const lastRow = rowLengths.length - 1;
  switch (key) {
    case "ArrowRight":
      return { row: at.row, col: clampCol(at.row, at.col + 1) };
    case "ArrowLeft":
      return { row: at.row, col: clampCol(at.row, at.col - 1) };
    case "ArrowDown": {
      const row = Math.min(lastRow, at.row + 1);
      return { row, col: clampCol(row, at.col) };
    }
    case "ArrowUp": {
      const row = Math.max(0, at.row - 1);
      return { row, col: clampCol(row, at.col) };
    }
    case "Home":
      return { row: at.row, col: 0 };
    case "End":
      return { row: at.row, col: clampCol(at.row, Infinity) };
    default:
      return null;
  }
}
