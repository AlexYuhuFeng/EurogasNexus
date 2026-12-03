import type { ReactNode } from "react";

/**
 * Decision item (design system addition `.nx-dec`): one thing the desk may decide on, as a line
 * the eye can take in at once: what it is, the figure that ranks it, and on the side what it is
 * worth and how long is left. The product never acts on it; opening it shows the case.
 */
export interface DecisionItemProps {
  what: ReactNode;
  /** The figure under the line: "net of transport 0.41 €/MWh · 1 h ago". */
  figure?: ReactNode;
  /** Worth and countdown, right-aligned. */
  side?: ReactNode;
  onOpen?: () => void;
  selected?: boolean;
  className?: string;
}

export function DecisionItem({ what, figure, side, onOpen, selected, className }: DecisionItemProps) {
  const body = (
    <>
      <span className="nx-dec-what">{what}</span>
      {side ? <span className="nx-dec-side">{side}</span> : null}
      {figure ? <span className="nx-dec-figure">{figure}</span> : null}
    </>
  );
  const classes = ["nx-dec", selected ? "nx-dec-selected" : "", className].filter(Boolean).join(" ");
  if (!onOpen) return <div className={classes}>{body}</div>;
  return (
    <button type="button" className={`${classes} nx-dec-button`} aria-pressed={selected ?? undefined} onClick={onOpen}>
      {body}
    </button>
  );
}
