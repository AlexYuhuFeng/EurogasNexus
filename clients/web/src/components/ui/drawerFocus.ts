/**
 * Where focus goes back when a drawer closes (review item 19). Drawers are non-modal: while one is
 * open the user can open another from the screen (a second price, a spread), so the opener is the
 * last place focus was outside any drawer, not the element that opened the first one.
 */

export const DRAWER_SELECTOR = ".nx-drawer";

/**
 * What another layer above a drawer looks like: while one is open, Esc belongs to it and the drawer
 * stays (review item 12: one Esc, the topmost layer only).
 */
export const LAYER_ABOVE_DRAWER_SELECTOR =
  "dialog[open], [aria-modal=true], [role=dialog], [role=alertdialog], [role=menu], [role=listbox]";

interface FocusNode {
  closest(selector: string): unknown;
  readonly isConnected?: boolean;
}

/** An element outside every drawer that can take focus back; null for the body or a drawer's own. */
export function outsideDrawer<T extends FocusNode>(node: T | null | undefined, body: unknown): T | null {
  if (!node || node === body || typeof node.closest !== "function") return null;
  return node.closest(DRAWER_SELECTOR) ? null : node;
}

/** The element focus returns to: the last one focused outside any drawer, else the opener. */
export function returnFocusTarget<T extends FocusNode>(lastOutside: T | null, opener: T | null): T | null {
  if (lastOutside && lastOutside.isConnected !== false) return lastOutside;
  if (opener && opener.isConnected !== false) return opener;
  return null;
}

/** Whether a layer above the drawer (a dialog, the command bar, a menu or listbox) takes Esc. */
export function layerAboveDrawer(root: { querySelector(selector: string): unknown } | null | undefined): boolean {
  return Boolean(root?.querySelector(LAYER_ABOVE_DRAWER_SELECTOR));
}
