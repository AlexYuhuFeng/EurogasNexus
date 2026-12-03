/**
 * Countdown (design system addition `.nx-cd`): the time left to a deadline and the clock time
 * it falls at. Minute resolution, nothing ticks; neutral over an hour, watch under an hour,
 * breach under ten minutes. Past the time it says what happened, never a negative count.
 *
 * Pure: the caller passes the clock (`nowMs`) so a test pins it.
 */
import { MARKET_TIME_ZONE, zoneAbbreviation } from "../../app/time/timeFormat.ts";

/** UK time: GB items (NBP and the GB system) are dated in it (design amendment 2). */
export const UK_TIME_ZONE = "Europe/London";

const GB_WORDS = /\b(NBP|GB|UK|National Grid|Easington|Bacton|St Fergus|Milford Haven|Isle of Grain)\b/i;

/**
 * The zone an item is dated in: UK time for GB items, else the continent's CET/CEST (the
 * abbreviation follows the date). Pass its hubs, or the words that name it.
 */
export function deskTimeZone(subject: string | readonly (string | null | undefined)[] | null | undefined): string {
  const words = Array.isArray(subject) ? subject.filter(Boolean).join(" ") : (subject as string | null | undefined) ?? "";
  return GB_WORDS.test(words) ? UK_TIME_ZONE : MARKET_TIME_ZONE;
}

/**
 * The zone as the desk writes it: "UK" for UK time (GMT or BST, the desk says UK), else the
 * abbreviation for the date (CET in winter, CEST in summer).
 */
export function deskZoneLabel(instant: Date, timeZone: string): string {
  return timeZone === UK_TIME_ZONE ? "UK" : zoneAbbreviation(instant, timeZone);
}

/** "14:05 CET" or "13:05 UK": a clock with its zone, for the top bar's two clocks. */
export function zonedClock(nowMs: number, timeZone: string): string {
  const instant = new Date(nowMs);
  const p = parts(instant, timeZone);
  return `${p.hour}:${p.minute} ${deskZoneLabel(instant, timeZone)}`;
}

export type CountdownTone = "neutral" | "watch" | "breach";

export interface CountdownFigure {
  /** "38 min", "2 h 38 min", "3 d 4 h"; null once the time has passed. */
  left: string | null;
  /** The clock time it falls at, in the market's zone: "15:00 CET", "Fri 11:00 CET", "15 Dec 11:00 CET". */
  at: string;
  /** What the list's deadline column shows first: the count inside 3 hours, else the clock or day. */
  headline: string;
  tone: CountdownTone;
  past: boolean;
  /** Whole minutes left (negative once past). */
  minutes: number;
}

const WATCH_MINUTES = 60;
const BREACH_MINUTES = 10;
/** Inside this many minutes the deadline column shows the count rather than the clock. */
const COUNT_FIRST_MINUTES = 180;

export function countdownTone(minutes: number): CountdownTone {
  if (minutes < BREACH_MINUTES) return "breach";
  if (minutes < WATCH_MINUTES) return "watch";
  return "neutral";
}

/** Remaining time in desk words: "under 1 min", "38 min", "2 h 38 min", "3 d 4 h". */
export function leftText(minutes: number): string {
  if (minutes < 1) return "under 1 min";
  if (minutes < 60) return `${minutes} min`;
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  const mins = minutes % 60;
  if (days > 0) return hours > 0 ? `${days} d ${hours} h` : `${days} d`;
  return mins > 0 ? `${hours} h ${mins} min` : `${hours} h`;
}

function parts(instant: Date, timeZone: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of new Intl.DateTimeFormat("en-GB", {
    timeZone,
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(instant)) {
    out[part.type] = part.value;
  }
  return out;
}

function dayKey(instant: Date, timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(instant);
}

/**
 * The clock time of a deadline as the desk writes it: "15:00 CET" today, "Fri 11:00 CET" within
 * the week, "15 Dec 11:00 CET" beyond.
 */
export function clockText(targetMs: number, nowMs: number, timeZone = MARKET_TIME_ZONE): string {
  const target = new Date(targetMs);
  const p = parts(target, timeZone);
  const time = `${p.hour}:${p.minute}`;
  const zone = deskZoneLabel(target, timeZone);
  if (dayKey(target, timeZone) === dayKey(new Date(nowMs), timeZone)) return `${time} ${zone}`;
  const days = Math.abs(targetMs - nowMs) / 86_400_000;
  if (days < 6.5) return `${p.weekday} ${time} ${zone}`;
  return `${p.day} ${p.month} ${time} ${zone}`;
}

/** The headline of a deadline that is not close: the clock today, the weekday this week, else the date. */
function laterHeadline(targetMs: number, nowMs: number, timeZone: string): string {
  const target = new Date(targetMs);
  const p = parts(target, timeZone);
  const time = `${p.hour}:${p.minute}`;
  if (dayKey(target, timeZone) === dayKey(new Date(nowMs), timeZone)) return time;
  if ((targetMs - nowMs) / 86_400_000 < 6.5) return `${p.weekday} ${time}`;
  return `${p.day} ${p.month}`;
}

export function countdown(targetIso: string | number | null | undefined, nowMs: number, timeZone = MARKET_TIME_ZONE): CountdownFigure | null {
  if (targetIso === null || targetIso === undefined || targetIso === "") return null;
  const targetMs = typeof targetIso === "number" ? targetIso : Date.parse(targetIso);
  if (!Number.isFinite(targetMs)) return null;
  const minutes = Math.floor((targetMs - nowMs) / 60_000);
  const past = targetMs <= nowMs;
  const at = clockText(targetMs, nowMs, timeZone);
  if (past) return { left: null, at, headline: laterHeadline(targetMs, nowMs, timeZone), tone: "neutral", past, minutes };
  return {
    left: leftText(minutes),
    at,
    headline: minutes < COUNT_FIRST_MINUTES ? leftText(minutes) : laterHeadline(targetMs, nowMs, timeZone),
    tone: countdownTone(minutes),
    past,
    minutes,
  };
}
