/**
 * The live connection's state, where a trader looks (the top bar): a quiet "Live" while
 * updates arrive; "Delayed" or "Reconnecting" with the time of the last update when they do
 * not, so a figure that stopped moving is never mistaken for a market that stopped moving
 * (app/data/liveStream.ts); "Live updates paused", once for the tab, when the server would not
 * open its stream (pages then re-read on a timer). Nothing is shown while nothing is live.
 */
import { useLiveStatus } from "@/app/hooks/useLive";
import { Instant } from "./Instant";

type Translate = (key: string, options?: Record<string, unknown>) => string;

/**
 * The state shown: a connection that is live while a source on screen is delayed is not "Live"
 * in green (design amendment 3), it is "Live · 2 delayed", in the watch tone with a mark.
 */
export function liveIndicatorState(state: string, delayedSources: number): string {
  return state === "live" && delayedSources > 0 ? "live_delayed" : state;
}

export function LiveIndicator({ t, delayedSources = 0 }: { t: Translate; delayedSources?: number }) {
  const status = useLiveStatus();
  if (status.state === "idle") return null;
  // What is on screen is current as of the last time the server was heard from.
  const last = status.lastEventAt ?? status.lastChangeAt;
  const shown = liveIndicatorState(status.state, delayedSources);
  const degraded = status.state === "stale" || status.state === "offline" || status.state === "paused";
  return (
    <span
      className="ds-live-indicator"
      data-live-state={shown}
      role="status"
      aria-live={degraded || shown === "live_delayed" ? "polite" : "off"}
      title={shown === "live_delayed" ? t("live.title.live_delayed", { count: delayedSources }) : t(`live.title.${status.state}`)}
    >
      <span className="ds-live-dot" aria-hidden="true" />
      {shown === "live_delayed" ? <span className="ds-live-mark" aria-hidden="true">!</span> : null}
      <span className="ds-live-label">{shown === "live_delayed" ? t("live.state.live_delayed", { count: delayedSources }) : t(`live.state.${status.state}`)}</span>
      {degraded && last !== null ? (
        <Instant className="ds-live-time" value={last} seconds date="auto" prefix={t("live.last_update")} />
      ) : null}
    </span>
  );
}
