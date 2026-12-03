/**
 * Toast (design system addition `.nx-toast`): one short confirmation of something the user just
 * did ("Copied 12 rows", "Saved"), one at a time, gone after six seconds. Never a warning or an
 * alert: those belong to the alert strip and the alerts drawer.
 */
export interface ToastMessage {
  id: number;
  text: string;
}

export const TOAST_MS = 6_000;

type Listener = (toast: ToastMessage | null) => void;

let current: ToastMessage | null = null;
let nextId = 1;
let timer: ReturnType<typeof setTimeout> | null = null;
const listeners = new Set<Listener>();

function publish(): void {
  for (const listener of listeners) listener(current);
}

/** Show one toast; a newer one replaces the shown one. Returns its id. */
export function showToast(text: string, ms = TOAST_MS): number {
  if (timer) clearTimeout(timer);
  current = { id: nextId++, text };
  const id = current.id;
  publish();
  timer = setTimeout(() => dismissToast(id), ms);
  return id;
}

/** Remove the toast (only the one with this id, when given). */
export function dismissToast(id?: number): void {
  if (!current || (id !== undefined && current.id !== id)) return;
  current = null;
  if (timer) clearTimeout(timer);
  timer = null;
  publish();
}

export function currentToast(): ToastMessage | null {
  return current;
}

export function subscribeToast(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
