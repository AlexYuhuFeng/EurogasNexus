import type { ReactNode } from "react";

/**
 * The page contract's first element (design basis H.1): one muted sentence under the title, in
 * the reader's terms, naming the decision the page helps with. At most 110 characters; always
 * visible; no "how to" prose (that is PanelHelp's "?" and the glossary).
 */
export const PURPOSE_MAX_CHARS = 110;

export function PageIntro({ purpose, id, className = "page-intro", children }: { purpose: string; id?: string; className?: string; children?: ReactNode }) {
  if (!purpose) return null;
  return (
    // The title keeps the whole sentence where a narrow layout cuts it to one line (the phone map).
    // `className` places the same line elsewhere (the purpose on the title's line, `nx-page-purpose`).
    <p className={className} data-purpose={id ?? ""} title={purpose}>
      {purpose}
      {children}
    </p>
  );
}
