import type { ReactNode } from "react";

/**
 * The page contract's first element (design basis H.1): one muted sentence under the title, in
 * the reader's terms, naming the decision the page helps with. At most 110 characters; always
 * visible; no "how to" prose (that is PanelHelp's "?" and the glossary).
 */
export const PURPOSE_MAX_CHARS = 110;

export function PageIntro({ purpose, id, children, inline = false }: { purpose: string; id?: string; children?: ReactNode; inline?: boolean }) {
  if (!purpose) return null;
  return (
    // The title keeps the whole sentence where a narrow layout cuts it to one line (the phone map).
    // `inline`: the design's page head, the purpose on the title's line.
    <p className={inline ? "nx-page-purpose" : "page-intro"} data-purpose={id ?? ""} title={purpose}>
      {purpose}
      {children}
    </p>
  );
}
