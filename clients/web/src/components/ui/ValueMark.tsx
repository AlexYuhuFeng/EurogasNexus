import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

/**
 * The marks a value can carry (design system addition `.mk`), at most one per value, after the
 * number. Prices first, provenance on demand: a mark appears only when the value is not a live
 * reading. "no source" is words in the value's place, never a zero.
 *
 * - `ref`      a reference value as of a date ("ref 2 Dec")
 * - `stale`    a value older than its cadence ("◷ 4 min")
 * - `hand`     entered by hand ("by hand")
 * - `estimate` the product's estimate, not a published figure ("estimate")
 * - `differs`  two sources disagree ("differs")
 * - `pays`     a costed option pays ("pays")
 */
export type ValueMarkKind = "ref" | "stale" | "hand" | "estimate" | "differs" | "pays";


export interface ValueMarkProps {
  kind: ValueMarkKind;
  /** The visible text; defaults to the mark's word. "ref 2 Dec", "◷ 4 min". */
  children?: ReactNode;
  /** What the mark means in full, read by assistive technology and shown as the tooltip. */
  title?: string;
}

export function valueMarkClass(kind: ValueMarkKind): string {
  return `nx-mark nx-mark-${kind}`;
}

export function ValueMark({ kind, children, title }: ValueMarkProps) {
  const { t } = useTranslation();
  return (
    <em className={valueMarkClass(kind)} data-mark={kind} title={title}>
      {children ?? t(`nx.mark.${kind}`)}
    </em>
  );
}

/** "no source": no connected source publishes this value. Words, never a zero or a dash. */
export function NoSource({ title, children }: { title?: string; children?: ReactNode }) {
  const { t } = useTranslation();
  return (
    <em className="nx-nosrc" data-mark="no-source" title={title ?? t("nx.mark.no_source_title")}>
      {children ?? t("nx.mark.no_source")}
    </em>
  );
}
