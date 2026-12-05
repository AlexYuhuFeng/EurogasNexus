import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { countdown, countdownWords, type CountdownFigure, type CountdownWords } from "./countdownModel";

/** The countdown's words in the reader's language (review item 18). */
export function useCountdownWords(): CountdownWords {
  const { t } = useTranslation();
  return useMemo(() => countdownWords(t as (key: string, options?: Record<string, unknown>) => string), [t]);
}

/**
 * Countdown (design system addition `.nx-cd`): a label, the time left and the clock time it falls
 * at. Minute resolution; the caller passes the clock (`nowMs`, from `useNow(60_000)` in the app,
 * pinned in tests) so nothing ticks inside. Past the time it says `pastText` (what happened),
 * never a negative count.
 */
export interface CountdownProps {
  /** What closes: "Gate closes", "Auction closes". */
  label?: string;
  target: string | number | null | undefined;
  nowMs: number;
  /** What happened once the time has passed: "Closed 15:00", "Gate passed". Defaults to the clock time. */
  pastText?: string;
  size?: "sm" | "md";
  /** One line: label, count, clock side by side (lists, the position line). */
  inline?: boolean;
  className?: string;
  /** The zone the clock is said in (UK time for GB items); the market's CET/CEST by default. */
  timeZone?: string;
}

export function countdownClass(figure: CountdownFigure, size: "sm" | "md" = "md", inline = false): string {
  return [
    "nx-cd",
    size === "sm" ? "nx-cd-sm" : "",
    inline ? "nx-cd-inline" : "",
    figure.tone === "neutral" ? "" : `nx-cd-${figure.tone}`,
    figure.past ? "nx-cd-past" : "",
  ]
    .filter(Boolean)
    .join(" ");
}

export function Countdown({ label, target, nowMs, pastText, size = "md", inline = false, className, timeZone }: CountdownProps) {
  const words = useCountdownWords();
  const figure = countdown(target, nowMs, timeZone, words);
  if (!figure) return null;
  const main = figure.past ? (pastText ?? figure.at) : figure.left;
  return (
    <span className={[countdownClass(figure, size, inline), className].filter(Boolean).join(" ")} data-tone={figure.tone}>
      {label ? <span>{label}</span> : null}
      <strong>{main}</strong>
      {figure.past ? null : <em>{figure.at}</em>}
    </span>
  );
}
