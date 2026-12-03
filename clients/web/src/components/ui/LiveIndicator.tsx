/**
 * The live connection's state, where a trader looks (the top bar): a quiet "Live" while
 * updates arrive; "Delayed" or "Reconnecting" with the time of the last update when they do
 * not, so a figure that stopped moving is never mistaken for a market that stopped moving
 * (app/data/liveStream.ts); "Live updates paused", once for the tab, when the server would not
 * open its stream (pages then re-read on a timer). Nothing is shown while nothing is live.
 */
import { useLiveStatus } from "@/app/hooks/useLive";
import { Instant } from "./Instant";
import { liveIndicatorState } from "./liveIndicatorModel";

type Translate = (key: string, options?: Record<string, unknown>) => string;

export { liveIndicatorState } from "./liveIndicatorModel";

export function LiveIndicator({ t, delayedSources = 0, simulated = false }: { t: Translate; delayedSources?: number; simulated?: boolean }) {
  const status = useLiveStatus();
  if (status.state === "idle") return null;
  // What is on screen is current as of the last time the server was heard from.
  const last = status.lastEventAt ?? status.lastChangeAt;
  const shown = liveIndicatorState(status.state, delayedSources, simulated);
  const degraded = status.state === "stale" || status.state === "offline" || status.state === "paused";
  return (
    <span
      className="ds-live-indicator"
      data-live-state={shown}
      role="status"
      aria-live={degraded || shown === "live_delayed" ? "polite" : "off"}
      title={shown === "live_delayed" ? t("live.title.live_delayed", { count: delayedSources }) : shown === "simulated" ? t("live.title.simulated") : t(`live.title.${status.state}`)}
    >
      <span className="ds-live-dot" aria-hidden="true" />
      {shown === "live_delayed" ? <span className="ds-live-mark" aria-hidden="true">!</span> : null}
      <span className="ds-live-label">{shown === "live_delayed" ? t("live.state.live_delayed", { count: delayedSources }) : shown === "simulated" ? t("live.state.simulated") : t(`live.state.${status.state}`)}</span>
      {degraded && last !== null ? (
        <Instant className="ds-live-time" value={last} seconds date="auto" prefix={t("live.last_update")} />
      ) : null}
    </span>
  );
}
