/**
 * The top bar's one data-status pill (review round 3, A1): one state machine, one precedence.
 *
 * - Any figure on screen simulated: the pill always says "Simulated" (purple), whatever the
 *   connection does; delayed figures add "· N delayed", a recompute adds "· updating".
 * - Otherwise a store that does not answer, a connection that dropped, delayed figures and
 *   incomplete reads say so, in that order.
 * - "Live" only when the connection is live and nothing on screen is simulated or delayed.
 * - Never empty once the shell has loaded: with no live stream it says "Data current".
 *
 * Every state has a text label; `short` is the one word a phone shows. Pure.
 */

export type PillTone = "simulated" | "watch" | "down" | "ok" | "neutral";

export interface DataPillInput {
  /** The live connection: idle | connecting | live | stale | offline | paused. */
  live: string;
  /** Any figure on screen comes from the simulated source. */
  simulated: boolean;
  /** Sources on screen the board or Today marks delayed. */
  delayed: number;
  /** A kept result on screen is being recomputed (meta.view). */
  refreshing: boolean;
  health: "checking" | "ok" | "attention" | "down";
  /** Failed reads, stale figures and source issues the status panel lists. */
  problems: number;
}

export interface PillPart {
  key: string;
  values?: Record<string, unknown>;
}

export interface DataPill {
  tone: PillTone;
  /** The state's name, for `data-pill-state` and tests. */
  state: string;
  parts: PillPart[];
  short: PillPart;
}

export function dataPill(input: DataPillInput): DataPill {
  const parts: PillPart[] = [];
  let tone: PillTone;
  let state: string;
  if (input.simulated) {
    tone = "simulated";
    state = "simulated";
    parts.push({ key: "data.pill.simulated" });
  } else if (input.health === "down") {
    tone = "down";
    state = "down";
    parts.push({ key: "data.pill.down" });
  } else if (input.live === "stale" || input.live === "offline") {
    tone = "watch";
    state = "reconnecting";
    parts.push({ key: "data.pill.reconnecting" });
  } else if (input.delayed > 0) {
    tone = "watch";
    state = "delayed";
    parts.push({ key: "data.pill.delayed", values: { count: input.delayed } });
  } else if (input.problems > 0 || input.health === "attention") {
    tone = "watch";
    state = "incomplete";
    parts.push(input.problems > 0 ? { key: "data.pill.issues", values: { count: input.problems } } : { key: "data.pill.incomplete" });
  } else if (input.health === "checking") {
    tone = "neutral";
    state = "checking";
    parts.push({ key: "data.pill.checking" });
  } else if (input.live === "paused") {
    tone = "neutral";
    state = "paused";
    parts.push({ key: "data.pill.paused" });
  } else if (input.live === "live") {
    tone = "ok";
    state = "live";
    parts.push({ key: "data.pill.live" });
  } else {
    tone = "ok";
    state = "current";
    parts.push({ key: "data.pill.current" });
  }
  // What else is true, after the state: delayed figures under a simulated or reconnecting state,
  // and a recompute in progress.
  if (state !== "delayed" && input.delayed > 0) parts.push({ key: "data.pill.delayed_suffix", values: { count: input.delayed } });
  if (input.refreshing) parts.push({ key: "data.pill.updating" });
  const short: PillPart = state === "simulated"
    ? { key: "data.pill.short.simulated" }
    : state === "delayed"
      ? { key: "data.pill.short.delayed", values: { count: input.delayed } }
      : { key: `data.pill.short.${state}` };
  return { tone, state, parts, short };
}
