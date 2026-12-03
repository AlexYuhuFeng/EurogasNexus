/** The live indicator's state, kept apart from the component so a unit test can reach it. */

/**
 * The state shown: a connection that is live while a source on screen is delayed is not "Live"
 * in green (design amendment 3), it is "Live · 2 delayed", in the watch tone with a mark.
 */
export function liveIndicatorState(state: string, delayedSources: number, simulated = false): string {
  if (state === "live" && delayedSources > 0) return "live_delayed";
  // Prices on screen from the simulated source: the connection may be live, the market is not
  // (rule 17): "Simulated" in the simulated tone, never the green "Live".
  if (simulated && (state === "live" || state === "connecting")) return "simulated";
  return state;
}
