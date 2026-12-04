/**
 * An instant on screen: a `<time>` in the reader's zone with the zone named ("00:57 CET"), the full
 * instant as its tooltip and the UTC instant as `dateTime` (app/time/timeFormat.ts).
 */
import { useTranslation } from "react-i18next";
import { formatInstant } from "@/app/time/timeFormat";
import { useInstantFormatter } from "@/app/time/useInstant";
import { deskTimeZone, deskZoneLabel } from "./countdownModel";

export function Instant({
  value,
  seconds,
  date,
  fallback = "–",
  prefix,
  className,
  hub,
}: {
  value: string | number | Date | null | undefined;
  seconds?: boolean;
  date?: "auto" | "always" | "never";
  fallback?: string;
  /** Words before the time inside the same element ("as of"). */
  prefix?: string;
  className?: string;
  /** A hub's item (a cargo's ETA at TTF): shown in the hub's own zone, named as the desk names
   *  it ("01:00 CET", "13:00 UK"), not in the reader's (review round 3, R14). */
  hub?: string | null;
}) {
  const format = useInstantFormatter();
  const { i18n } = useTranslation();
  const zone = hub ? deskTimeZone(hub) : undefined;
  const local = zone ? formatInstant(value, { seconds, date, language: i18n.language, preference: "device", deviceZone: zone }) : null;
  const shown = zone ? (local && { ...local, text: `${local.text.slice(0, local.text.length - local.zone.length)}${deskZoneLabel(new Date(local.iso), zone)}` }) : format(value, { seconds, date });
  if (!shown) return <span className={className}>{fallback}</span>;
  return (
    <time className={className} dateTime={shown.iso} title={shown.title}>
      {prefix ? `${prefix} ` : ""}
      {shown.text}
    </time>
  );
}
