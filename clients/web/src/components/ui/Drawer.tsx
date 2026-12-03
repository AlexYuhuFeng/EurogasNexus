import { useEffect, useId, useLayoutEffect, useRef, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { IconButton } from "./Button";

/**
 * Drawer (design system addition `.nx-drawer`): detail docked to the end of the screen under the
 * top bar, non-modal, so the screen that opened it stays readable and live. One at a time (the
 * screen that hosts it owns which one is open). Esc closes it and focus returns to what opened
 * it. `md` is 640 px (a contract, a spread, an index), `lg` 1280 px (a case, the map).
 */
export interface DrawerProps {
  open: boolean;
  title: ReactNode;
  /** One line after the title: hub, unit, source, as of. */
  meta?: ReactNode;
  size?: "md" | "lg";
  onClose: () => void;
  /** Actions in the head, before the close button (Copy, Open in …). */
  actions?: ReactNode;
  /** The provenance line or the drawer's one action. */
  footer?: ReactNode;
  children: ReactNode;
  className?: string;
  /** For acceptance and for the screen that hosts it. */
  testId?: string;
}

/** The drawer's top: under the top bar and the alert strip, wherever the main area starts. */
function mainTop(): number | null {
  if (typeof document === "undefined") return null;
  const main = document.querySelector("main");
  if (!main) return null;
  const top = main.getBoundingClientRect().top;
  return Number.isFinite(top) && top > 0 ? Math.round(top) : null;
}

export function Drawer({ open, title, meta, size = "md", onClose, actions, footer, children, className, testId }: DrawerProps) {
  const { t } = useTranslation();
  const titleId = useId();
  const ref = useRef<HTMLElement>(null);
  const opener = useRef<Element | null>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useLayoutEffect(() => {
    if (!open) return;
    const top = mainTop();
    if (top !== null) ref.current?.style.setProperty("--nx-drawer-top", `${top}px`);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    opener.current = document.activeElement;
    const node = ref.current;
    // Move focus into the drawer unless the opener asked to keep it (a list the arrows still drive).
    if (node && !node.contains(document.activeElement)) node.focus({ preventScroll: true });
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      // An open dialog or the command bar handles its own Escape first.
      if (document.querySelector("dialog[open]")) return;
      event.preventDefault();
      closeRef.current();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      const back = opener.current;
      if (back instanceof HTMLElement && back.isConnected) back.focus({ preventScroll: true });
    };
  }, [open]);

  if (!open) return null;
  return (
    <aside
      ref={ref}
      className={["nx-drawer", size === "lg" ? "nx-drawer-lg" : "", className].filter(Boolean).join(" ")}
      role="complementary"
      aria-labelledby={titleId}
      tabIndex={-1}
      data-testid={testId}
      style={{ outline: "none" } as CSSProperties}
    >
      <header className="nx-drawer-head">
        <div className="nx-drawer-titles">
          <h2 id={titleId}>{title}</h2>
          {meta ? <span className="nx-drawer-meta">{meta}</span> : null}
        </div>
        {actions}
        <IconButton icon="close" label={t("nx.drawer.close")} variant="quiet" onClick={onClose} />
      </header>
      <div className="nx-drawer-body">{children}</div>
      {footer ? <footer className="nx-drawer-foot">{footer}</footer> : null}
    </aside>
  );
}
