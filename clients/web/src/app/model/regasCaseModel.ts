/**
 * A slot auction or cargo quote case as the Opportunities area shows it (web client design): its
 * steps (Quote, Netback, Outcome) and the design's words for the regas desk's figures. Pure.
 *
 * The regas desk's own keys (`regas.*`) and its state names are left as they are; the case
 * screen answers these keys with the words below, so the break-even slot price reads as a
 * reference and the room at the entered bid never as a limit.
 */
import type { RegasCaseAnswerDTO } from "../../api/regasAuction.ts";

/** The regas desk's key → the key of the design's words. */
export const CASE_WORDS: Readonly<Record<string, string>> = {
  "regas.list.title": "opp.case.list_title",
  "regas.answer.title": "opp.case.answer_title",
  "regas.answer.bid_at_most": "opp.case.target_price",
  "regas.answer.headroom": "opp.case.room",
  "regas.answer.break_even_note": "opp.case.hub_break_even_note",
  "regas.state.room": "opp.case.state.room",
  "regas.state.at_limit": "opp.case.state.at_break_even",
  "regas.state.stop": "opp.case.state.not_viable",
  "regas.drivers.title": "opp.case.drivers_title",
  "regas.col.change": "opp.case.col_change",
  "regas.cost.max_bid": "opp.case.target_price",
};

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
export function caseSteps(data: RegasCaseAnswerDTO | null): CaseStep[] {
  if (!data) {
    return [
      { id: "quote", state: "todo", detail: "reading" },
      { id: "netback", state: "locked", detail: "later" },
      { id: "outcome", state: "locked", detail: "later" },
    ];
  }
  const { case: item, answer } = data;
  const open = item.state === "open";
  const quoted = answer.computed;
  return [
    { id: "quote", state: quoted ? "done" : "attn", detail: quoted ? "done" : "missing" },
    { id: "netback", state: !quoted ? "locked" : open ? "now" : "done", detail: !quoted ? "after_quote" : open ? "running" : "done" },
    { id: "outcome", state: open ? "locked" : "done", detail: open ? "after_result" : item.state },
  ];
}

/** The two reference figures (design amendment 1): the API holds only the one with the margin. */
export interface CaseReferences {
  targetPrice: string | null;
  breakEven: null;
  unit: string | null;
  /** An illustration (no real inputs): the figure is an estimate. */
  estimate: boolean;
  /** Valued on simulated prices. */
  simulated: boolean;
}

export function caseReferences(data: RegasCaseAnswerDTO | null): CaseReferences {
  const answer = data?.answer;
  if (!answer || !answer.computed) return { targetPrice: null, breakEven: null, unit: null, estimate: false, simulated: false };
  const unit = answer.quotation === "per_mwh" ? `${answer.currency}/MWh` : answer.currency;
  // The answer's own precision (the panel shows the same figure at three decimals per MWh).
  const raw = answer.max_bid_quoted ?? null;
  const value = raw !== null && answer.quotation === "per_mwh" && Number.isFinite(Number(raw)) ? Number(raw).toFixed(3) : raw;
  return { targetPrice: value, breakEven: null, unit, estimate: answer.state === "illustration", simulated: Boolean(answer.simulated) };
}
