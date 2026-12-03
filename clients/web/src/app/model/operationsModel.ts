/**
 * Operations (key 2, web client design stage 2): one rolling timeline of every physical flow,
 * whatever its source (beach entry, terminal send-out, storage, the schedule, hub trades), for
 * today's gas day and the days after it. Pure: the screen passes the timeline read
 * (`GET /api/desk/operations/timeline`), the capacity held (`GET /api/capacity/bookings`) and the
 * clock, so a test pins everything.
 *
 * What it never does: add quantities across hubs or across gas days (each figure is one hub on
 * one gas day, in that hub's desk unit), invent a status the server did not record, or send
 * anything. The instruction sheet is prepared here from the recorded lines; a person sends it to
 * the scheduling agent and records it (`POST /api/desk/gas-day/status`).
 */
import type {
  CapacityBookingDTO,
  GasDayQuantityDTO,
  OperationsCellDTO,
  OperationsHubDTO,
  OperationsHubDayDTO,
  OperationsRowDTO,
  OperationsStatusDTO,
  OperationsTimelineDTO,
} from "../../api/client.ts";
import { deskTimeZone } from "../../components/ui/countdownModel.ts";

export type OpsLayout = "ultra" | "wide" | "desk" | "tablet" | "phone";

/** Days shown at each width (spec, "At each width": 2560 eight, 1920 five, 1440 four). */
export const DAYS_SHOWN: Readonly<Record<OpsLayout, number>> = { ultra: 8, wide: 5, desk: 4, tablet: 3, phone: 3 };

export type SourceFilter = "all" | "beach" | "cargoes" | "storage" | "trades";
export const SOURCE_FILTERS: readonly SourceFilter[] = ["all", "beach", "cargoes", "storage", "trades"];

const FILTER_GROUPS: Readonly<Record<Exclude<SourceFilter, "all">, OperationsRowDTO["group"]>> = {
  beach: "entry",
  cargoes: "send_out",
  storage: "storage",
  trades: "trades",
};

export function filterRows(rows: readonly OperationsRowDTO[], filter: SourceFilter): OperationsRowDTO[] {
  if (filter === "all") return [...rows];
  return rows.filter((row) => row.group === FILTER_GROUPS[filter]);
}

/** The status as the desk says it: to instruct, instructed, confirmed by the agent, changed. */
export type StatusWord = "to_instruct" | "instructed" | "confirmed" | "changed" | "queried" | "done";

export function statusWord(status: string | null | undefined): StatusWord | null {
  switch (status) {
    case "to_send":
      return "to_instruct";
    case "sent":
      return "instructed";
    case "confirmed":
      return "confirmed";
    case "renominated":
      return "changed";
    case "mismatch_queried":
      return "queried";
    case "done":
      return "done";
    default:
      return null;
  }
}

/** Statuses after which the sheet line has gone to the agent. */
const SENT = new Set(["sent", "confirmed", "renominated", "done", "mismatch_queried"]);
const CONFIRMED = new Set(["confirmed", "done"]);

/** A cell's second line: its status on a tracked day, else how the quantity is known. */
export type CellWord = StatusWord | "contract" | "scheduled" | "cargo_plan" | "slot" | "booked" | "nominated" | "forecast";

export function cellWord(cell: OperationsCellDTO, tracked: boolean): CellWord {
  const status = tracked ? statusWord(cell.status?.status) : null;
  if (status) return status;
  switch (cell.basis) {
    case "contract_quantity":
      return tracked ? "contract" : "forecast";
    case "scheduled":
      return "scheduled";
    case "cargo_plan":
      return "cargo_plan";
    case "slot":
      return "slot";
    case "booked":
    case "booked_today":
      return "booked";
    case "nominated":
      return "nominated";
    default:
      return "forecast";
  }
}

/** The tone a cell's word takes: action wanted, done, changed, neutral. */
export function wordTone(word: CellWord | null): "attn" | "ok" | "watch" | "neutral" {
  if (word === "to_instruct" || word === "queried") return "attn";
  if (word === "confirmed" || word === "done") return "ok";
  if (word === "changed") return "watch";
  return "neutral";
}

/** The visible window of gas days: `start` is an index into the timeline's days. */
export function visibleDays(timeline: OperationsTimelineDTO | null | undefined, start: number, count: number): OperationsTimelineDTO["days"] {
  const days = timeline?.days ?? [];
  const from = Math.max(0, Math.min(start, Math.max(0, days.length - count)));
  return days.slice(from, from + count);
}

/**
 * The days a hub's balance is provisional on: a scheduled line (offtake, storage, an import)
 * runs on an earlier day and is missing on this one, so the schedule for the day is not in yet
 * and the net would read long or short for a reason that is not a position.
 */
export function provisionalDays(hub: OperationsHubDTO, days: readonly string[]): Set<string> {
  const out = new Set<string>();
  const scheduled = hub.rows.filter((row) => Object.values(row.days).some((cell) => cell.basis === "scheduled"));
  if (scheduled.length === 0) return out;
  for (const day of days) {
    if (scheduled.some((row) => !row.days[day] && Object.keys(row.days).some((other) => other < day))) out.add(day);
  }
  return out;
}

export type BalanceWord = "in_band" | "to_sell" | "to_buy" | "provisional";

export function balanceWord(day: OperationsHubDayDTO, provisional: boolean): BalanceWord {
  if (provisional) return "provisional";
  if (day.state === "long") return "to_sell";
  if (day.state === "short") return "to_buy";
  return "in_band";
}

/* ------------------------------------------------------------------ deadlines */

export interface DeadlineLine {
  key: string;
  atMs: number;
  timeZone: string;
  passed: boolean;
  kind: "instruct" | "renominate" | "cutoff" | "mismatch";
  hub: string;
  gasDay: string;
  /** Lines still to instruct (instruct), lines open (renominate). */
  count: number;
  /** The lines it is about (for the screen to say which). */
  labels: string[];
}

/**
 * What must be done by when, from the recorded statuses and the hubs' cut-offs: per hub and
 * tracked gas day, the lines still to instruct by their nomination cut-off; the hub's next
 * nomination cut-off for the day ahead; the last renomination of today's gas day while lines are
 * open; a mismatch beyond tolerance. Coming first by time, then the passed ones as their own
 * group (the screen heads it), at most `limit` passed.
 */
export function deadlineLines(timeline: OperationsTimelineDTO | null | undefined, nowMs: number, limit = 12): DeadlineLine[] {
  if (!timeline) return [];
  const tracked = timeline.days.filter((day) => day.tracked).map((day) => day.gas_day);
  const out = new Map<string, DeadlineLine>();
  const add = (line: Omit<DeadlineLine, "passed">, label?: string) => {
    const known = out.get(line.key);
    if (known) {
      known.count += line.count;
      if (label && !known.labels.includes(label)) known.labels.push(label);
      return;
    }
    out.set(line.key, { ...line, labels: label ? [label] : [], passed: line.atMs <= nowMs });
  };
  for (const hub of timeline.hubs) {
    const timeZone = deskTimeZone(hub.hub);
    for (const gasDay of tracked) {
      const day = hub.days.find((item) => item.gas_day === gasDay);
      for (const row of hub.rows) {
        const status = row.days[gasDay]?.status;
        if (!status) continue;
        const atMs = status.deadline ? Date.parse(status.deadline.at_utc) : NaN;
        if (status.status === "to_send" && Number.isFinite(atMs)) {
          add({ key: `instruct:${hub.hub}:${gasDay}:${atMs}`, atMs, timeZone, kind: "instruct", hub: hub.hub, gasDay, count: 1, labels: [] }, row.label);
        }
        if (status.mismatch?.over_tolerance && Number.isFinite(atMs)) {
          add({ key: `mismatch:${hub.hub}:${gasDay}:${row.key}`, atMs, timeZone, kind: "mismatch", hub: hub.hub, gasDay, count: 1, labels: [] }, row.label);
        }
      }
      if (!day) continue;
      // The hub's own cut-offs for the day: the nomination (day-ahead) and, on today's gas day,
      // the last renomination while anything is open.
      const nomination = day.cutoffs.find((cut) => cut.key === "nomination" || cut.key === "window");
      if (nomination && gasDay !== tracked[0]) {
        const atMs = Date.parse(nomination.at_utc);
        if (Number.isFinite(atMs)) add({ key: `cutoff:${hub.hub}:${gasDay}`, atMs, timeZone, kind: "cutoff", hub: hub.hub, gasDay, count: 0, labels: [] });
      }
      const renomination = day.cutoffs.find((cut) => cut.key === "last_renomination");
      const open = hub.rows.filter((row) => {
        const status = row.days[gasDay]?.status?.status;
        return status === "sent" || status === "to_send";
      });
      if (renomination && gasDay === tracked[0] && open.length) {
        const atMs = Date.parse(renomination.at_utc);
        if (Number.isFinite(atMs)) add({ key: `renominate:${hub.hub}:${gasDay}`, atMs, timeZone, kind: "renominate", hub: hub.hub, gasDay, count: open.length, labels: open.map((row) => row.label) });
      }
    }
  }
  const lines = [...out.values()];
  const coming = lines.filter((line) => !line.passed).sort((a, b) => a.atMs - b.atMs || a.hub.localeCompare(b.hub));
  const passed = lines.filter((line) => line.passed).sort((a, b) => b.atMs - a.atMs).slice(0, limit);
  return [...coming, ...passed];
}

/* ------------------------------------------------------------------ the instruction sheet */

export interface SheetLine {
  hub: string;
  unit: string;
  ref: string;
  step: string;
  rowKey: string;
  label: string;
  point: string | null;
  book: string | null;
  quantity: GasDayQuantityDTO;
  /** The recorded status (to_send, sent, confirmed, renominated...). */
  status: string;
  origin: string;
  by: string | null;
  atUtc: string | null;
  mismatch: OperationsStatusDTO["mismatch"] | null;
  simulated: boolean;
}

export interface TradeNotice {
  hub: string;
  unit: string;
  /** Number of trades behind the figure. */
  trades: number;
  /** Net of the hub's trades on the day, signed into the hub. */
  quantity: GasDayQuantityDTO;
  simulated: boolean;
}

export interface InstructionSheet {
  gasDay: string;
  lines: SheetLine[];
  trades: TradeNotice[];
  stage: "prepared" | "sent" | "confirmed" | "empty";
  toInstruct: number;
  sent: number;
  confirmed: number;
  /** Who recorded the newest status by hand, and when (a colleague's instruction). */
  lastManual: { by: string; atUtc: string } | null;
}

function sumQuantity(cells: readonly OperationsCellDTO[], unit: string): GasDayQuantityDTO {
  const mwh = cells.reduce((total, cell) => total + cell.quantity.mwh, 0);
  const value = cells.reduce((total, cell) => total + cell.quantity.value, 0);
  return { value: unit === "th/d" ? Math.round(value) : Math.round(value * 10) / 10, unit: unit as GasDayQuantityDTO["unit"], mwh: Math.round(mwh * 10) / 10 };
}

/**
 * The gas day's instruction sheet: every line the scheduling agent nominates (a status is
 * recorded for it), and per hub the trades the hub's notifications carry. The stage is the
 * slowest line's: prepared while any line is still to instruct, sent once every line has gone,
 * confirmed once the agent confirmed every one.
 */
export function instructionSheet(timeline: OperationsTimelineDTO | null | undefined, gasDay: string): InstructionSheet {
  const lines: SheetLine[] = [];
  const trades: TradeNotice[] = [];
  for (const hub of timeline?.hubs ?? []) {
    const tradeCells: OperationsCellDTO[] = [];
    for (const row of hub.rows) {
      const cell = row.days[gasDay];
      if (!cell) continue;
      if (row.group === "trades") {
        tradeCells.push(cell);
        continue;
      }
      const status = cell.status;
      if (!status) continue;
      lines.push({
        hub: hub.hub,
        unit: hub.unit,
        ref: cell.ref,
        step: status.step,
        rowKey: row.key,
        label: row.label,
        point: row.point,
        book: row.book,
        quantity: cell.quantity,
        status: status.status,
        origin: status.origin,
        by: status.by,
        atUtc: status.at_utc,
        mismatch: status.mismatch ?? null,
        simulated: cell.simulated,
      });
    }
    if (tradeCells.length) {
      trades.push({ hub: hub.hub, unit: hub.unit, trades: tradeCells.length, quantity: sumQuantity(tradeCells, hub.unit), simulated: tradeCells.some((cell) => cell.simulated) });
    }
  }
  const toInstruct = lines.filter((line) => !SENT.has(line.status)).length;
  const sent = lines.filter((line) => SENT.has(line.status)).length;
  const confirmed = lines.filter((line) => CONFIRMED.has(line.status)).length;
  const manual = lines
    .filter((line) => line.origin === "manual" && line.by && line.atUtc)
    .sort((a, b) => String(b.atUtc).localeCompare(String(a.atUtc)))[0];
  return {
    gasDay,
    lines,
    trades,
    stage: lines.length === 0 ? "empty" : toInstruct > 0 ? "prepared" : confirmed === lines.length ? "confirmed" : "sent",
    toInstruct,
    sent,
    confirmed,
    lastManual: manual ? { by: manual.by as string, atUtc: manual.atUtc as string } : null,
  };
}

/** Which lines a "Record as sent" or "Record confirmed" writes: only those not already there. */
export function linesToRecord(sheet: InstructionSheet, target: "sent" | "confirmed"): SheetLine[] {
  if (target === "sent") return sheet.lines.filter((line) => !SENT.has(line.status));
  return sheet.lines.filter((line) => SENT.has(line.status) && !CONFIRMED.has(line.status));
}

/** The step a status is recorded on: a line once changed stays a renomination. */
export function recordStep(line: SheetLine): string {
  return line.step === "lng_send_out" ? "lng_send_out" : line.step === "renomination" ? "renomination" : "nomination";
}

export interface SheetWords {
  title: string;
  hub: string;
  point: string;
  flow: string;
  quantity: string;
  unit: string;
  status: string;
  trades: string;
  statusWord: (status: string) => string;
  tradeLabel: (count: number) => string;
}

/**
 * The sheet as tab-separated text (Copy for Excel, Download): a title line, then a header row
 * with the units column, then one line per nominated line and per hub's trade notifications.
 * Each quantity stays in its hub's unit; nothing is totalled across hubs.
 */
export function sheetTable(sheet: InstructionSheet, words: SheetWords): string {
  const rows: string[][] = [[words.title], [words.hub, words.point, words.flow, words.quantity, words.unit, words.status]];
  for (const line of sheet.lines) {
    rows.push([line.hub, line.point ?? "", line.label, String(line.quantity.value), line.unit, words.statusWord(line.status)]);
  }
  for (const trade of sheet.trades) {
    rows.push([trade.hub, "", words.tradeLabel(trade.trades), String(trade.quantity.value), trade.unit, words.trades]);
  }
  return rows.map((row) => row.map((cell) => cell.replace(/[\t\r\n]+/g, " ")).join("\t")).join("\n");
}

/** The tracked day a sheet opens on: the first whose sheet still has a line to instruct, else tomorrow. */
export function defaultSheetDay(timeline: OperationsTimelineDTO | null | undefined): string | null {
  const tracked = (timeline?.days ?? []).filter((day) => day.tracked).map((day) => day.gas_day);
  const open = tracked.find((day) => instructionSheet(timeline, day).toInstruct > 0);
  return open ?? tracked[1] ?? tracked[0] ?? null;
}

/* ------------------------------------------------------------------ capacity */

export interface CapacityLine {
  booking: CapacityBookingDTO;
  hub: string;
  /** The flows through the facility on the day, each in its hub's unit, with their MWh. */
  rows: { label: string; mwh: number; quantity: GasDayQuantityDTO }[];
  /** Held per day in MWh/d where the booking's unit allows it; null when it does not. */
  heldMwh: number | null;
  neededMwh: number;
  /** Needed less held, in MWh/d (positive: short). */
  shortMwh: number | null;
}

const PER_DAY_FACTORS: Readonly<Record<string, number>> = { "MWh/d": 1, "kWh/d": 0.001, "GWh/d": 1000, "kWh/h": 0.024 };

function words(text: string | null | undefined): string[] {
  return String(text ?? "")
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((word) => word.length > 2 && !["entry", "exit", "terminal", "point", "supply", "the"].includes(word));
}

/** Whether a booking's facility is the line's point or terminal (a shared distinctive word). */
export function facilityMatches(booking: CapacityBookingDTO, row: OperationsRowDTO): boolean {
  const facility = new Set([...words(booking.facility_name), ...words(booking.facility_id)]);
  const subject = row.group === "send_out" ? words(row.label) : words(row.point);
  return subject.some((word) => facility.has(word));
}

/**
 * Capacity held against need on a gas day: each per-day booking in force on the day, with the
 * flows through its facility and how much of them it covers. Only bookings in a per-day energy
 * unit are compared; a slot or a pool is listed without a comparison.
 */
export function capacityLines(timeline: OperationsTimelineDTO | null | undefined, bookings: readonly CapacityBookingDTO[], gasDay: string): CapacityLine[] {
  const out: CapacityLine[] = [];
  for (const booking of bookings) {
    if (booking.released_at_utc) continue;
    if (booking.first_gas_day > gasDay || booking.last_gas_day < gasDay) continue;
    for (const hub of timeline?.hubs ?? []) {
      const rows = hub.rows
        .filter((row) => row.group !== "trades" && row.days[gasDay] && facilityMatches(booking, row))
        .filter((row) => (booking.direction === "EXIT" ? row.direction === "out" : booking.direction === "ENTRY" ? row.direction === "in" : true))
        .map((row) => ({ label: row.label, mwh: Math.abs(row.days[gasDay].quantity.mwh), quantity: row.days[gasDay].quantity }));
      if (!rows.length) continue;
      const factor = booking.quantity_basis === "per_day" ? PER_DAY_FACTORS[booking.quantity_unit] : undefined;
      const heldMwh = factor === undefined ? null : booking.quantity * factor;
      const neededMwh = rows.reduce((total, row) => total + row.mwh, 0);
      out.push({ booking, hub: hub.hub, rows, heldMwh, neededMwh, shortMwh: heldMwh === null ? null : Math.round((neededMwh - heldMwh) * 10) / 10 });
    }
  }
  return out.sort((a, b) => (b.shortMwh ?? -Infinity) - (a.shortMwh ?? -Infinity));
}

/** A row's capacity on a day: the matching booking's held against the flow, else null. */
export function rowCapacity(lines: readonly CapacityLine[], row: OperationsRowDTO): CapacityLine | null {
  return lines.find((line) => line.rows.some((item) => item.label === row.label)) ?? null;
}

/* ------------------------------------------------------------------ cargo send-out */

/** The cargoes sending out on any shown day, with their days (the drawer's delivery by day). */
export function cargoesInSendOut(timeline: OperationsTimelineDTO | null | undefined): { cargoId: string; hub: string; label: string; days: { gasDay: string; quantity: GasDayQuantityDTO }[] }[] {
  const out = [];
  for (const hub of timeline?.hubs ?? []) {
    for (const row of hub.rows) {
      if (!row.cargo_id) continue;
      out.push({
        cargoId: row.cargo_id,
        hub: hub.hub,
        label: row.label,
        days: Object.values(row.days)
          .sort((a, b) => a.gas_day.localeCompare(b.gas_day))
          .map((cell) => ({ gasDay: cell.gas_day, quantity: cell.quantity })),
      });
    }
  }
  return out;
}

/* ------------------------------------------------------------------ the screen's state */

export type OpsState = "loading" | "error" | "empty" | "stale" | "ready";

/**
 * Pending says reading, a failure says what failed, empty only after a successful empty read;
 * a failed refresh with an answer on screen is stale (the answer stays readable, its age said).
 */
export function opsState(read: { data: OperationsTimelineDTO | undefined; loading: boolean; error: unknown }): OpsState {
  if (read.data) {
    if (read.error) return "stale";
    return read.data.populated ? "ready" : "empty";
  }
  if (read.error) return "error";
  return "loading";
}

/** Whether the role may record a status (the server's permission answer, never a persona). */
export function canRecordStatus(permissions: readonly string[] | null | undefined): boolean {
  return Array.isArray(permissions) && permissions.includes("gas_day.record");
}

/* ------------------------------------------------------------------ figures */

const GROUPED = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const GROUPED_ONE = new Intl.NumberFormat("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/**
 * A quantity as the desk writes it: th/d whole therms; MWh/d whole above 100, else one decimal.
 * Signed (+ into the hub, − out) with the true minus sign; zero reads "0".
 */
export function quantityText(value: number | null | undefined, unit: string, signed = true): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "–";
  const whole = unit === "th/d" || Math.abs(value) >= 100;
  const rounded = whole ? Math.round(value) : Math.round(value * 10) / 10;
  if (rounded === 0) return "0";
  const body = (whole ? GROUPED : GROUPED_ONE).format(Math.abs(rounded));
  if (!signed) return rounded < 0 ? `−${body}` : body;
  return `${rounded < 0 ? "−" : "+"}${body}`;
}

/** A money figure in its currency, whole units: "EUR 3,360". */
export function moneyText(value: number | null | undefined, currency: string): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "–";
  return `${currency} ${GROUPED.format(Math.round(value))}`;
}
