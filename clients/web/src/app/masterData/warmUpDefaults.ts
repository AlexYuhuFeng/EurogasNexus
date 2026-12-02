/**
 * Canonical default query parameters shared between cold-start warm-up (`warmUpSteps.ts`)
 * and the lazy-loaded Book/Research workspaces. Keeping these pure constants out of React
 * component files prevents `warmUpSteps.ts` from pulling heavy chart/workbench chunks into
 * the initial entry bundle.
 */

export const DAILY_BALANCE_FIRST = { hub: "NBP", days: 7 } as const;

export const LANDING_CODES = [
  "norway",
  "uk_terminal",
  "dornum",
  "emden",
  "zeebrugge",
  "dunkerque",
  "nybro",
  "easington",
  "st_fergus",
];

export const SHARE_DAYS = 365;

export const STORAGE_MULTIPLE_CODES = [
  "AT",
  "BE",
  "BG",
  "CZ",
  "DE",
  "DK",
  "ES",
  "FR",
  "HR",
  "HU",
  "IT",
  "LV",
  "NL",
  "PL",
  "PT",
  "RO",
  "SE",
  "SK",
];

export const LNG_COUNTRY_CODES = [
  "EU",
  "BE",
  "DE",
  "ES",
  "FI",
  "FR",
  "GR",
  "HR",
  "IT",
  "LT",
  "NL",
  "PL",
  "PT",
];
