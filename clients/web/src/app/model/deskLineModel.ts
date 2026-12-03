/**
 * The desk line (design amendment 4): one compact line under the top bar, in every area, with
 * three figures a trader keeps an eye on wherever they are:
 *
 * - **P&L today**, marked as an estimate (the book's day change before the close of day), summed
 *   only where the hubs' units agree; otherwise per unit.
 * - **The largest mandate use**, or a breach when there is one (desk-wide, amendment 5).
 * - **The selected contract's net position** (the board's choice), else the front month's, per
 *   hub in its native unit: never a sum across hubs (review round 3, A4).
 *
 * Pure: takes the Today read and the board's choice; says "no source" rather than a zero.
 */
import type { DeskTodayDTO, TodayBookRowDTO, TodayKeyFiguresRowDTO } from "../../api/types/portfolio.ts";

/** The chosen contract's nets, read live (not a snapshot taken at the click). */
export interface DeskSelectionNets {
  contract: string;
  nets: { hub: string; net: number | null; unit: string | null }[];
  /** "reading" until the ladder answers; "no_deals" when the book holds none; "flat" when every net is zero. */
  state: "reading" | "no_deals" | "flat" | "held";
}

/**
 * The selected contract's net at each hub from the position ladder's board view
 * (`positionOnBoard`). `rowCount` is the ladder's row count: none means no deals, which is not
 * the same as a flat book (review item 8). Pure.
 */
export function selectionNets(
  contract: { key: string; label: string } | null,
  board: Record<string, Record<string, { net: number | null; unit: string }>> | null,
  rowCount: number | null,
  hubs: readonly string[],
): DeskSelectionNets | null {
  if (!contract) return null;
  if (board === null || rowCount === null) return { contract: contract.label, nets: [], state: "reading" };
  const row = board[contract.key] ?? {};
  const nets = hubs.map((hub) => ({ hub, net: row[hub]?.net ?? null, unit: row[hub]?.unit ?? null }));
  if (rowCount === 0) return { contract: contract.label, nets, state: "no_deals" };
  const held = nets.some((item) => item.net !== null && item.net !== 0);
  return { contract: contract.label, nets, state: held ? "held" : "flat" };
}

export interface DeskLineFigure {
  value: number | null;
  unit: string | null;
  label?: string;
  /** Simulated, stale or an estimate: what the mark beside it says. */
  estimate?: boolean;
  simulated?: boolean;
  stale?: boolean;
}

export interface DeskLine {
  pnl: DeskLineFigure[];
  /** The tightest limit, labelled by what the server says it is (a credit line or a mandate). */
  mandate: (DeskLineFigure & { name: string; kind: "credit" | "mandate"; limitKind: string; valuedAt: string | null; breach: boolean; breaches: number }) | null;
  position: (DeskLineFigure & { contract: string; selected: boolean; hubs: { hub: string; value: number | null; unit: string | null }[] }) | null;
}

function keyFigures(today: DeskTodayDTO | null | undefined): TodayKeyFiguresRowDTO | null {
  return (today?.rows?.find((row) => row?.key === "key_figures") as TodayKeyFiguresRowDTO | undefined) ?? null;
}

function bookRow(today: DeskTodayDTO | null | undefined): TodayBookRowDTO | null {
  return (today?.rows?.find((row) => row?.key === "book") as TodayBookRowDTO | undefined) ?? null;
}

const STALE = new Set(["stale", "late"]);

/**
 * Lines and mandates in breach, counted as the Limits page counts them (breach or expired), from
 * the server's own count where it gives one (review T20: one count from one source).
 */
export function limitsBreached(counts: { breach?: number; expired?: number; limits_breached?: number } | null | undefined): number {
  if (!counts) return 0;
  if (typeof counts.limits_breached === "number") return counts.limits_breached;
  return (counts.breach ?? 0) + (counts.expired ?? 0);
}

export function deskLine(
  today: DeskTodayDTO | null | undefined,
  selection: { contract: string | null; nets: { hub: string; net: number | null; unit: string | null }[]; selected?: boolean } | null,
): DeskLine {
  const book = bookRow(today);
  const byUnit = new Map<string, DeskLineFigure>();
  for (const hub of book?.hubs ?? []) {
    const change = hub.day_pnl_change;
    if (!change || "empty" in change || change.value === null || change.value === undefined) continue;
    const unit = change.unit || "";
    const entry = byUnit.get(unit) ?? { value: 0, unit, estimate: true, simulated: false, stale: false };
    entry.value = (entry.value ?? 0) + Number(change.value);
    entry.simulated = entry.simulated || Boolean(change.simulated);
    entry.stale = entry.stale || STALE.has(String(change.state ?? ""));
    byUnit.set(unit, entry);
  }
  const keys = keyFigures(today);
  const limit = keys?.tightest_limit ?? null;
  const mandate = limit
    ? {
        name: limit.name,
        kind: limit.kind === "credit" ? ("credit" as const) : ("mandate" as const),
        // An older server that does not say what the limit is: "limit", never a guess (item 17).
        limitKind: limit.limit_kind ?? "limit",
        valuedAt: limit.valued_at ?? null,
        value: limit.utilisation_pct,
        unit: "%",
        breach: limit.status === "breach" || limit.status === "expired" || limitsBreached(limit.counts) > 0,
        breaches: limitsBreached(limit.counts),
        simulated: Boolean(limit.simulated),
      }
    : null;
  let position: DeskLine["position"] = null;
  if (selection?.contract) {
    const hubs = selection.nets.filter((item) => item.net !== null).map((item) => ({ hub: item.hub, value: item.net, unit: item.unit }));
    position = { contract: selection.contract, value: hubs.length ? hubs[0].value : null, unit: hubs[0]?.unit ?? null, selected: selection.selected ?? true, hubs };
  }
  return { pnl: [...byUnit.values()], mandate, position };
}

/** How long a read may run before the desk line says it is not available (review round 3, A3). */
export const DESK_READ_TIMEOUT_MS = 30_000;

export type DeskReadState =
  | { kind: "reading" }
  | { kind: "ready" }
  | { kind: "kept"; atMs: number }
  | { kind: "unavailable"; reason: "error" | "timeout"; detail: string | null };

/**
 * What a desk-line figure may say about its read (review round 3, A3): the empty-state sentence
 * ("no deals captured yet") only after a successful read that returned nothing. Before that it
 * is "reading…", or the last known value with its age when one is kept; an error, or a read
 * still running after `DESK_READ_TIMEOUT_MS`, says "not available" with the reason. Pure.
 */
export function deskReadState(input: {
  hasData: boolean;
  loading: boolean;
  error: string | null;
  loadingSinceMs: number | null;
  keptAtMs: number | null;
  nowMs: number;
}): DeskReadState {
  if (input.hasData) return { kind: "ready" };
  if (input.keptAtMs !== null) return { kind: "kept", atMs: input.keptAtMs };
  if (input.error) return { kind: "unavailable", reason: "error", detail: input.error };
  if (input.loading && input.loadingSinceMs !== null && input.nowMs - input.loadingSinceMs >= DESK_READ_TIMEOUT_MS) {
    return { kind: "unavailable", reason: "timeout", detail: null };
  }
  return { kind: "reading" };
}
