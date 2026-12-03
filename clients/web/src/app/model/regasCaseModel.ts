/**
 * A slot auction or cargo quote case as the Opportunities area shows it (web client design): its
 * steps (Quote, Netback, Outcome) and the design's words for the regas desk's figures. Pure.
 *
 * The regas desk's own keys (`regas.*`) and its state names are left as they are; the case
 * screen answers these keys with the words below, so the break-even slot price reads as a
 * reference and the room at the entered bid never as a limit.
 */
import type { RegasCaseAnswerDTO } from "../../api/regasAuction.ts";

/**
 * The regas desk's key → the key of the design's words. Only where the panel's own words differ
 * from the design: the panel now says "Price at target margin" and shows the server's break-even
 * slot price itself, so those keys pass through.
 */
export const CASE_WORDS: Readonly<Record<string, string>> = {
  "regas.list.title": "opp.case.list_title",
  "regas.answer.headroom": "opp.case.room",
  "regas.state.room": "opp.case.state.room",
  "regas.state.at_limit": "opp.case.state.at_break_even",
  "regas.state.stop": "opp.case.state.not_viable",
};

/**
 * Where a case stands, from its state and its close against one clock (review B1): an open case
 * whose close has passed is awaiting its result, not "auction running", wherever it is shown.
 */
export type CaseStage = "running" | "awaiting_result" | "won" | "lost" | "lapsed";

export function caseStage(item: { state: string; auction_closes_at_utc?: string | null }, nowMs: number): CaseStage {
  if (item.state !== "open") return item.state as CaseStage;
  const closes = item.auction_closes_at_utc ? Date.parse(item.auction_closes_at_utc) : NaN;
  return Number.isFinite(closes) && closes <= nowMs ? "awaiting_result" : "running";
}

export type CaseStepId = "quote" | "netback" | "outcome";

export interface CaseStep {
  id: CaseStepId;
  state: "done" | "now" | "attn" | "locked" | "todo";
  /** The detail line's key suffix: `opp.case.step.<id>.<detail>`. */
  detail: string;
}

/**
 * Quote is done once the case has its inputs and the answer is computed (else it needs them);
 * Netback is where an open case is; Outcome waits for the result, then says it.
 */
export function caseSteps(data: RegasCaseAnswerDTO | null, nowMs: number = Date.now()): CaseStep[] {
  if (!data) {
    return [
      { id: "quote", state: "todo", detail: "reading" },
      { id: "netback", state: "locked", detail: "later" },
      { id: "outcome", state: "locked", detail: "later" },
    ];
  }
  const { case: item, answer } = data;
  const stage = caseStage(item, nowMs);
  const quoted = answer.computed;
  const quote: CaseStep = { id: "quote", state: quoted ? "done" : "attn", detail: quoted ? "done" : "missing" };
  if (stage === "running") {
    return [
      quote,
      { id: "netback", state: quoted ? "now" : "locked", detail: quoted ? "running" : "after_quote" },
      { id: "outcome", state: "locked", detail: "after_result" },
    ];
  }
  if (stage === "awaiting_result") {
    return [
      quote,
      { id: "netback", state: quoted ? "done" : "locked", detail: quoted ? "done" : "after_quote" },
      { id: "outcome", state: "now", detail: "awaiting_result" },
    ];
  }
  return [
    quote,
    { id: "netback", state: quoted ? "done" : "locked", detail: quoted ? "done" : "after_quote" },
    { id: "outcome", state: "done", detail: stage },
  ];
}
