import type { CSSProperties, KeyboardEvent, ReactNode } from "react";

/**
 * Board row (design system addition, `--ds-row-board`): one row of a price board, 24 px (22 px
 * compact), tabular numerals, a column template the board supplies. A selectable row is an
 * option of the board's listbox: the arrows move between rows (the board drives them) and Enter
 * opens what the row is about.
 */
export interface BoardRowProps {
  /** The grid template, e.g. "58px repeat(5, minmax(0, 1fr))". */
  columns: string;
  children: ReactNode;
  head?: boolean;
  selected?: boolean;
  /** Present for a selectable row. */
  onSelect?: () => void;
  onOpen?: () => void;
  id?: string;
  className?: string;
  rowKey?: string;
}

export function BoardRow({ columns, children, head, selected, onSelect, onOpen, id, className, rowKey }: BoardRowProps) {
  const style = { gridTemplateColumns: columns } as CSSProperties;
  const classes = ["nx-board-row", head ? "nx-board-row-head" : "", selected ? "nx-board-row-selected" : "", className]
    .filter(Boolean)
    .join(" ");
  if (head) {
    return (
      <div className={classes} style={style} role="presentation">
        {children}
      </div>
    );
  }
  if (!onSelect && !onOpen) {
    return (
      <div className={classes} style={style} data-row={rowKey}>
        {children}
      </div>
    );
  }
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Enter" && onOpen) {
      event.preventDefault();
      onOpen();
    }
  };
  return (
    <div
      id={id}
      className={classes}
      style={style}
      role="option"
      aria-selected={selected ? "true" : "false"}
      data-row={rowKey}
      onClick={onSelect}
      onDoubleClick={onOpen}
      onKeyDown={onKeyDown}
    >
      {children}
    </div>
  );
}
