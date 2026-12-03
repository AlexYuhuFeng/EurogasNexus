/**
 * Hover explanations for the desk's tenor and term abbreviations (design amendment 7): WD, DA,
 * WE, WDNW, BOM, a month ("Jan-27"), a quarter ("Q2-27"), a season ("Win-27", "Sum-27"), a
 * calendar year ("Cal-27"), and the case words "level" and "room". Pure: returns the key and its
 * values, the caller translates.
 */
export interface TermTitle {
  key: string;
  values?: Record<string, string>;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const FIXED: Readonly<Record<string, string>> = {
  WD: "term.tenor.wd",
  DA: "term.tenor.da",
  WE: "term.tenor.we",
  WDNW: "term.tenor.wdnw",
  BOM: "term.tenor.bom",
  BOW: "term.tenor.bow",
  LEVEL: "term.level",
  ROOM: "term.room",
};

/** The explanation of a tenor as the board writes it, or null when it is not one. */
export function tenorTitle(label: string): TermTitle | null {
  const text = label.trim();
  const fixed = FIXED[text.toUpperCase()];
  if (fixed) return { key: fixed };
  let match = /^([A-Z][a-z]{2})-(\d{2})$/.exec(text);
  if (match && MONTHS.includes(match[1])) return { key: "term.tenor.month", values: { label: text, month: match[1], year: `20${match[2]}` } };
  match = /^Q([1-4])-(\d{2})$/.exec(text);
  if (match) {
    const first = (Number(match[1]) - 1) * 3;
    return { key: "term.tenor.quarter", values: { label: text, from: MONTHS[first], to: MONTHS[first + 2], year: `20${match[2]}` } };
  }
  match = /^(Win|Sum)-(\d{2})$/.exec(text);
  if (match) {
    const year = 2000 + Number(match[2]);
    return match[1] === "Win"
      ? { key: "term.tenor.winter", values: { label: text, year: String(year), next: String(year + 1) } }
      : { key: "term.tenor.summer", values: { label: text, year: String(year) } };
  }
  match = /^Cal-(\d{2})$/.exec(text);
  if (match) return { key: "term.tenor.cal", values: { label: text, year: `20${match[1]}` } };
  return null;
}
