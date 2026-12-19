/**
 * The marine-rules entry form and register, as pure functions (AGENTS.md rules 9, 17, 19).
 *
 * What a terminal's published access code or marine rules state is entered by hand, a second
 * person reviews it, and the server enforces both (`/api/lng/terminal-marine-rules`: OPERATOR to
 * enter or review; the reviewer is never the enterer). This module only builds the request the
 * server takes, says why a button is unavailable, and groups the register per terminal; it
 * grants nothing (rule 7). The bounds repeat the server's so a typing error is caught before it
 * is sent; the server stays the authority.
 */

import type {
  LngMarineRulesTerminalDTO,
  LngMilpMarineRulesBodyDTO,
  LngMilpMarineRulesDTO,
  LngMilpMarineRulesRegisterDTO,
} from "@/api/quantApi";

export const WINDOW_KINDS = ["tidal", "daylight", "none_stated"] as const;
export type WindowKind = (typeof WINDOW_KINDS)[number];

/** The permission that enters and reviews entries (the API's `source.run`). */
export const MARINE_RULES_PERMISSION = "source.run";
/** How far ahead the review-due reminder may be set (days from the entry). */
export const MAX_REVIEW_INTERVAL_DAYS = 400;

/** Sanity bounds on what a document can state, as the server holds them. */
export const BOUNDS = {
  slotDays: [0.25, 14],
  tidesPerSlot: [1, 20],
  tidalHours: [0, 12],
  windKn: [5, 80],
  waveM: [0.2, 10],
  visibilityM: [50, 20_000],
} as const;

export interface MarineRulesForm {
  terminalId: string;
  windowKind: WindowKind | "";
  slotDays: string;
  tidesPerSlot: string;
  tidalHours: string;
  windKn: string;
  waveM: string;
  visibilityM: string;
  documentTitle: string;
  documentUrl: string;
  documentIssuedOn: string;
  effectiveFrom: string;
  note: string;
  reviewDueOn: string;
  berthLatitude: string;
  berthLongitude: string;
  positionTitle: string;
  positionUrl: string;
  positionDate: string;
}

export const EMPTY_FORM: MarineRulesForm = {
  terminalId: "",
  windowKind: "",
  slotDays: "",
  tidesPerSlot: "",
  tidalHours: "",
  windKn: "",
  waveM: "",
  visibilityM: "",
  documentTitle: "",
  documentUrl: "",
  documentIssuedOn: "",
  effectiveFrom: "",
  note: "",
  reviewDueOn: "",
  berthLatitude: "",
  berthLongitude: "",
  positionTitle: "",
  positionUrl: "",
  positionDate: "",
};

export type FormProblemCode =
  | "required"
  | "number"
  | "whole"
  | "range"
  | "url"
  | "date"
  | "tidal_only"
  | "position_pair"
  | "position_source"
  | "position_source_orphan"
  | "review_due";

export interface FormProblem {
  field: keyof MarineRulesForm;
  code: FormProblemCode;
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

function parseNumber(text: string): number | null | "invalid" {
  const trimmed = text.trim().replace(",", ".");
  if (trimmed === "") return null;
  const value = Number(trimmed);
  return Number.isFinite(value) ? value : "invalid";
}

function isDate(text: string): boolean {
  return ISO_DATE.test(text) && !Number.isNaN(Date.parse(`${text}T00:00:00Z`));
}

function addDays(day: string, days: number): string {
  const moment = new Date(`${day}T00:00:00Z`);
  moment.setUTCDate(moment.getUTCDate() + days);
  return moment.toISOString().slice(0, 10);
}

/**
 * The request body for the form, or the problems that keep it from being sent. `today` is
 * the local date the reminder must lie after (`YYYY-MM-DD`).
 */
export function buildMarineRulesBody(
  form: MarineRulesForm,
  today: string,
): { body: LngMilpMarineRulesBodyDTO | null; problems: FormProblem[] } {
  const problems: FormProblem[] = [];
  const need = (field: keyof MarineRulesForm) => {
    if (!form[field].trim()) problems.push({ field, code: "required" });
  };
  const figure = (
    field: keyof MarineRulesForm,
    bounds: readonly [number, number],
    whole = false,
  ): number | null => {
    const value = parseNumber(form[field]);
    if (value === null) return null;
    if (value === "invalid") {
      problems.push({ field, code: "number" });
      return null;
    }
    if (whole && !Number.isInteger(value)) problems.push({ field, code: "whole" });
    else if (value < bounds[0] || value > bounds[1]) problems.push({ field, code: "range" });
    return value;
  };
  const optionalDate = (field: keyof MarineRulesForm): string | null => {
    const text = form[field].trim();
    if (!text) return null;
    if (!isDate(text)) problems.push({ field, code: "date" });
    return text;
  };

  need("terminalId");
  need("windowKind");
  need("documentTitle");
  need("documentUrl");
  if (form.documentUrl.trim() && !/^https?:\/\//.test(form.documentUrl.trim())) {
    problems.push({ field: "documentUrl", code: "url" });
  }
  const slotDays = figure("slotDays", BOUNDS.slotDays);
  const tidesPerSlot = figure("tidesPerSlot", BOUNDS.tidesPerSlot, true);
  const tidalHours = figure("tidalHours", BOUNDS.tidalHours);
  if (tidalHours !== null && form.windowKind !== "tidal") {
    problems.push({ field: "tidalHours", code: "tidal_only" });
  }
  const windKn = figure("windKn", BOUNDS.windKn);
  const waveM = figure("waveM", BOUNDS.waveM);
  const visibilityM = figure("visibilityM", BOUNDS.visibilityM);
  const issued = optionalDate("documentIssuedOn");
  const effective = optionalDate("effectiveFrom");

  const due = form.reviewDueOn.trim();
  if (!due) problems.push({ field: "reviewDueOn", code: "required" });
  else if (!isDate(due)) problems.push({ field: "reviewDueOn", code: "date" });
  else if (!(due > today && due <= addDays(today, MAX_REVIEW_INTERVAL_DAYS))) {
    problems.push({ field: "reviewDueOn", code: "review_due" });
  }

  // The berth position: both coordinates or neither, and then the publication it came from.
  const latitude = figure("berthLatitude", [-90, 90]);
  const longitude = figure("berthLongitude", [-180, 180]);
  const hasSource = [form.positionTitle, form.positionUrl, form.positionDate].some((text) => text.trim());
  if ((latitude === null) !== (longitude === null)) {
    problems.push({ field: latitude === null ? "berthLatitude" : "berthLongitude", code: "position_pair" });
  } else if (latitude !== null) {
    need("positionTitle");
    need("positionUrl");
    need("positionDate");
    if (form.positionUrl.trim() && !/^https?:\/\//.test(form.positionUrl.trim())) {
      problems.push({ field: "positionUrl", code: "url" });
    }
    const date = form.positionDate.trim();
    if (date && !isDate(date)) problems.push({ field: "positionDate", code: "date" });
    else if (date > today) problems.push({ field: "positionDate", code: "range" });
  } else if (hasSource) {
    problems.push({ field: "positionTitle", code: "position_source_orphan" });
  }
  if (problems.length > 0) return { body: null, problems };

  const body: LngMilpMarineRulesBodyDTO = {
    window_kind: form.windowKind as WindowKind,
    slot_days: slotDays,
    tides_per_slot: tidesPerSlot,
    tidal_hours_around_high_water: tidalHours,
    wind_limit_kn: windKn,
    wave_limit_hs_m: waveM,
    visibility_limit_m: visibilityM,
    document_title: form.documentTitle.trim(),
    document_url: form.documentUrl.trim(),
    document_issued_on: issued,
    effective_from: effective,
    note: form.note.trim(),
    review_due_on: due,
  };
  if (latitude !== null && longitude !== null) {
    body.berth_latitude = latitude;
    body.berth_longitude = longitude;
    body.position_source_title = form.positionTitle.trim();
    body.position_source_url = form.positionUrl.trim();
    body.position_source_date = form.positionDate.trim();
  }
  return { body, problems: [] };
}

/** Why an entry can or cannot be reviewed by this person (the server decides; this explains). */
export type ReviewAvailability = "reviewed" | "can_review" | "own_entry" | "no_permission";

export function reviewAvailability(
  rule: Pick<LngMilpMarineRulesDTO, "review_status" | "recorded_by">,
  principalId: string | null,
  permissions: readonly string[],
): ReviewAvailability {
  if (rule.review_status === "REVIEWED") return "reviewed";
  if (!permissions.includes(MARINE_RULES_PERMISSION)) return "no_permission";
  if (principalId !== null && rule.recorded_by === principalId) return "own_entry";
  return "can_review";
}

export interface TerminalRules {
  terminal: LngMarineRulesTerminalDTO;
  /** What the MILP reads for the terminal now: reviewed (held) or the newest candidate (indicative). */
  inForce: LngMilpMarineRulesDTO | null;
  /** Candidate versions waiting for a second person, other than the one in force. */
  candidates: LngMilpMarineRulesDTO[];
  /** Everything else, newest first: reviewed versions that were replaced. */
  earlier: LngMilpMarineRulesDTO[];
  /** A review is overdue on the version in force. */
  reviewOverdue: boolean;
}

/** The register per terminal, the terminals the server offers first by name, then any other. */
export function groupByTerminal(view: LngMilpMarineRulesRegisterDTO): {
  held: TerminalRules[];
  withoutRules: LngMarineRulesTerminalDTO[];
} {
  const known = new Map(view.terminals.map((terminal) => [terminal.terminal_id, terminal]));
  const byTerminal = new Map<string, LngMilpMarineRulesDTO[]>();
  for (const rule of view.rules) {
    byTerminal.set(rule.terminal_id, [...(byTerminal.get(rule.terminal_id) ?? []), rule]);
  }
  const held: TerminalRules[] = [];
  for (const [terminalId, rules] of byTerminal) {
    const terminal = known.get(terminalId) ?? { terminal_id: terminalId, name: terminalId, operator: null };
    const newestFirst = [...rules].sort((a, b) => b.recorded_at_utc.localeCompare(a.recorded_at_utc));
    const inForce = newestFirst.find((rule) => rule.in_force) ?? null;
    const rest = newestFirst.filter((rule) => rule !== inForce);
    held.push({
      terminal,
      inForce,
      candidates: rest.filter((rule) => rule.review_status === "CANDIDATE"),
      earlier: rest.filter((rule) => rule.review_status === "REVIEWED"),
      reviewOverdue: Boolean(inForce?.review_overdue),
    });
  }
  held.sort((a, b) => a.terminal.name.localeCompare(b.terminal.name));
  const withoutRules = view.terminals.filter((terminal) => !byTerminal.has(terminal.terminal_id));
  return { held, withoutRules };
}
