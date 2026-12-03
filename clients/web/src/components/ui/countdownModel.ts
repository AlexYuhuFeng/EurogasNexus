/**
 * Countdown (design system addition `.nx-cd`): the time left to a deadline and the clock time
 * it falls at. Minute resolution, nothing ticks; neutral over an hour, watch under an hour,
 * breach under ten minutes. Past the time it says what happened, never a negative count.
 *
 * Pure: the caller passes the clock (`nowMs`) so a test pins it.
 */
import { EN_MONTHS, MARKET_TIME_ZONE, zoneAbbreviation } from "../../app/time/timeFormat.ts";

/** UK time: GB items (NBP and the GB system) are dated in it (design amendment 2). */
export const UK_TIME_ZONE = "Europe/London";

const GB_WORDS = /\b(NBP|GB|UK|National Grid|National Gas|Easington|Bacton|St Fergus|Milford Haven|Isle of Grain)\b/i;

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
export function deskZoneLabel(instant: Date, timeZone: string, words: CountdownWords = EN_COUNTDOWN_WORDS): string {
  return timeZone === UK_TIME_ZONE ? words.uk : zoneAbbreviation(instant, timeZone);
}

/** "14:05 CET" or "13:05 UK": a clock with its zone, for the top bar's two clocks. */
export function zonedClock(nowMs: number, timeZone: string, words: CountdownWords = EN_COUNTDOWN_WORDS): string {
  const instant = new Date(nowMs);
  const p = parts(instant, timeZone);
  return `${p.hour}:${p.minute} ${deskZoneLabel(instant, timeZone, words)}`;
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

/**
 * The words a countdown is written in (review item 18): English by default, so a pure test
 * reads the desk's English; a screen passes `countdownWords(t)` (useCountdownWords) for its
 * language. Month short forms follow timeFormat.ts's EN_MONTHS ("Sep", not "Sept").
 */
export interface CountdownWords {
  underMinute: string;
  minutes: (n: number) => string;
  hours: (h: number, m: number) => string;
  days: (d: number, h: number) => string;
  uk: string;
  /** Sunday first. */
  weekdays: readonly string[];
  months: readonly string[];
  date: (day: number, month: string) => string;
  /** "in 22 min". */
  inTime: (left: string) => string;
  /** "passed 09:00". */
  passed: (at: string) => string;
}

export const EN_COUNTDOWN_WORDS: CountdownWords = {
  underMinute: "under 1 min",
  minutes: (n) => `${n} min`,
  hours: (h, m) => (m > 0 ? `${h} h ${m} min` : `${h} h`),
  days: (d, h) => (h > 0 ? `${d} d ${h} h` : `${d} d`),
  uk: "UK",
  weekdays: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
  months: EN_MONTHS,
  date: (day, month) => `${day} ${month}`,
  inTime: (left) => `in ${left}`,
  passed: (at) => `passed ${at}`,
};

type Translate = (key: string, options?: Record<string, unknown>) => string;

/** The countdown's words from the language's strings (`nx.cd.*`). */
export function countdownWords(t: Translate): CountdownWords {
  // Before the strings load (or in a bare render) t answers with the key: use the English words.
  const known = (key: string) => t(key) !== key;
  if (!known("nx.cd.minutes")) return EN_COUNTDOWN_WORDS;
  const list = (key: string, fallback: readonly string[]) => {
    const value = t(key);
    const items = value.split(",").map((item) => item.trim());
    return items.length === fallback.length ? items : fallback;
  };
  return {
    underMinute: t("nx.cd.under_minute"),
    minutes: (n) => t("nx.cd.minutes", { n }),
    hours: (h, m) => (m > 0 ? t("nx.cd.hours_minutes", { h, m }) : t("nx.cd.hours", { h })),
    days: (d, h) => (h > 0 ? t("nx.cd.days_hours", { d, h }) : t("nx.cd.days", { d })),
    uk: t("nx.cd.uk"),
    weekdays: list("nx.cd.weekdays", EN_COUNTDOWN_WORDS.weekdays),
    months: list("nx.cd.months", EN_COUNTDOWN_WORDS.months),
    date: (day, month) => t("nx.cd.date", { day, month }),
    inTime: (left) => t("nx.cd.in", { left }),
    passed: (at) => t("nx.cd.passed", { at }),
  };
}

/** Remaining time in desk words: "under 1 min", "38 min", "2 h 38 min", "3 d 4 h". */
export function leftText(minutes: number, words: CountdownWords = EN_COUNTDOWN_WORDS): string {
  if (minutes < 1) return words.underMinute;
  if (minutes < 60) return words.minutes(minutes);
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  const mins = minutes % 60;
  if (days > 0) return words.days(days, hours);
  return words.hours(hours, mins);
}

const WEEKDAY_INDEX: Readonly<Record<string, number>> = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };

interface ZonedParts {
  hour: string;
  minute: string;
  weekday: number;
  day: number;
  month: number;
}

function parts(instant: Date, timeZone: string): ZonedParts {
  const out: Record<string, string> = {};
  for (const part of new Intl.DateTimeFormat("en-US", {
    timeZone,
    weekday: "short",
    day: "numeric",
    month: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(instant)) {
    out[part.type] = part.value;
  }
  return { hour: out.hour, minute: out.minute, weekday: WEEKDAY_INDEX[out.weekday] ?? 0, day: Number(out.day), month: Number(out.month) };
}

function dayKey(instant: Date, timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(instant);
}

/**
 * The clock time of a deadline as the desk writes it: "15:00 CET" today, "Fri 11:00 CET" within
 * the week either side, "15 Dec 11:00 CET" beyond.
 */
export function clockText(targetMs: number, nowMs: number, timeZone = MARKET_TIME_ZONE, words: CountdownWords = EN_COUNTDOWN_WORDS): string {
  const target = new Date(targetMs);
  const p = parts(target, timeZone);
  const time = `${p.hour}:${p.minute}`;
  const zone = deskZoneLabel(target, timeZone, words);
  if (dayKey(target, timeZone) === dayKey(new Date(nowMs), timeZone)) return `${time} ${zone}`;
  const days = Math.abs(targetMs - nowMs) / 86_400_000;
  if (days < 6.5) return `${words.weekdays[p.weekday]} ${time} ${zone}`;
  return `${words.date(p.day, words.months[p.month - 1])} ${time} ${zone}`;
}

/**
 * The headline of a deadline that is not close: the clock today, the weekday within the coming
 * week, else the date. A passed deadline is never a bare weekday (an old "Mon" reads as next
 * Monday): it is the clock today, else the date.
 */
function laterHeadline(targetMs: number, nowMs: number, timeZone: string, words: CountdownWords): string {
  const target = new Date(targetMs);
  const p = parts(target, timeZone);
  const time = `${p.hour}:${p.minute}`;
  if (dayKey(target, timeZone) === dayKey(new Date(nowMs), timeZone)) return time;
  const ahead = (targetMs - nowMs) / 86_400_000;
  if (ahead > 0 && ahead < 6.5) return `${words.weekdays[p.weekday]} ${time}`;
  return words.date(p.day, words.months[p.month - 1]);
}

export function countdown(
  targetIso: string | number | null | undefined,
  nowMs: number,
  timeZone = MARKET_TIME_ZONE,
  words: CountdownWords = EN_COUNTDOWN_WORDS,
): CountdownFigure | null {
  if (targetIso === null || targetIso === undefined || targetIso === "") return null;
  const targetMs = typeof targetIso === "number" ? targetIso : Date.parse(targetIso);
  if (!Number.isFinite(targetMs)) return null;
  const minutes = Math.floor((targetMs - nowMs) / 60_000);
  const past = targetMs <= nowMs;
  const at = clockText(targetMs, nowMs, timeZone, words);
  if (past) return { left: null, at, headline: words.passed(laterHeadline(targetMs, nowMs, timeZone, words)), tone: "neutral", past, minutes };
  return {
    left: leftText(minutes, words),
    at,
    headline: minutes < COUNT_FIRST_MINUTES ? leftText(minutes, words) : laterHeadline(targetMs, nowMs, timeZone, words),
    tone: countdownTone(minutes),
    past,
    minutes,
  };
}

/** "12 min", "3 h": how old a delayed quote is, read at render. */
export function quoteAge(observedAt: string | null | undefined, nowMs: number = Date.now(), words: CountdownWords = EN_COUNTDOWN_WORDS): string {
  const at = observedAt ? Date.parse(observedAt) : NaN;
  if (!Number.isFinite(at)) return "";
  return leftText(Math.max(0, Math.floor((nowMs - at) / 60_000)), words);
}
