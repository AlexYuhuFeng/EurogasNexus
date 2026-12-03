/**
 * A slot auction or cargo quote case, opened from the Opportunities list (web client design):
 * the steps Quote, Netback and Outcome above the case, and the case itself.
 *
 * The case is the existing regas auction desk (`RegasAuctionPanel`), re-homed, not rewritten: its
 * reads, writes and API contract are unchanged. Two things change around it, both here:
 *
 * - **Wording.** The panel shows the two reference figures itself (the price at target margin and
 *   the server's break-even slot price) with the line that the product never bids; this wrapper
 *   adds no figure of its own and answers only the state names and the room with the design's
 *   words (`caseWords`).
 * - **Tone.** The answer's state badge is neutral whatever its sign (`.opp-case` in
 *   opportunities-screen.css): a negative room is "not viable at this level", not an alarm.
 *
 * Nothing here bids (AGENTS rule 8): a trader bids on the terminal's platform.
 */
import { useEffect, useMemo, useRef, useState } from "react";

import { api } from "@/api/client";
import type { RegasCaseAnswerDTO, RegasCasesDTO } from "@/api/regasAuction";
import { readKey, useCachedRead } from "@/app/data/readCache";
import { StepSequence, type StepItem } from "@/components/ui";
import { useNow } from "@/app/data/connection";
import { RegasAuctionPanel } from "@/components/RegasAuctionPanel";
import { caseSteps, CASE_WORDS } from "@/app/model/regasCaseModel";

type Translate = (key: string, options?: Record<string, unknown>) => string;

/** The panel's keys answered with the design's words (the rest pass through). */
export function caseWords(t: Translate): Translate {
  return (key, options) => {
    const replacement = CASE_WORDS[key];
    return t(replacement ?? key, options);
  };
}

function openCaseId(): string | null {
  return typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get("auction");
}

const STEP_TARGET: Readonly<Record<string, string>> = {
  quote: ".regas-inputs",
  netback: ".regas-answer",
  outcome: ".regas-close, .regas-inputs .trader-foot",
};

export function RegasCaseScreen({ t, language, canWrite }: { t: Translate; language: string; canWrite: boolean }) {
  const words = useMemo(() => caseWords(t), [t]);
  const list = useCachedRead<RegasCasesDTO>(readKey("/desk/regas-auctions"), (signal) => api.regasAuctions({ signal }).then((r) => r.data));
  const [caseId, setCaseId] = useState<string | null>(openCaseId);
  // While the panel shows its new-case form, no case is open here: no steps of another case and
  // no reference figures over the form (review item 6). The panel's state is its own; the form
  // on the page is what says it.
  const root = useRef<HTMLDivElement | null>(null);
  const [creating, setCreating] = useState(false);
  useEffect(() => {
    const follow = () => {
      setCaseId(openCaseId());
      setCreating(Boolean(root.current?.querySelector("[data-regas-form]")));
    };
    window.addEventListener("popstate", follow);
    // The panel writes `auction=` with replaceState when a case is chosen in its list.
    const timer = window.setInterval(follow, 500);
    return () => {
      window.removeEventListener("popstate", follow);
      window.clearInterval(timer);
    };
  }, []);
  const cases = list.data?.cases ?? [];
  const selected = creating ? null : caseId ?? cases.find((item) => item.state === "open")?.case_id ?? cases[0]?.case_id ?? null;
  const read = useCachedRead<RegasCaseAnswerDTO>(selected ? readKey(`/desk/regas-auctions/${selected}`) : null, (signal) => api.regasAuction(selected!, { signal }).then((r) => r.data));
  const nowMs = useNow(15_000);
  const steps: StepItem[] = caseSteps(read.data ?? null, nowMs).map((step) => ({
    id: step.id,
    state: step.state,
    title: t(`opp.case.step.${step.id}`),
    detail: t(`opp.case.step.${step.id}.${step.detail}`),
  }));
  const neutralSteps: StepItem[] = caseSteps(null).map((step) => ({ id: step.id, state: step.id === "quote" ? "now" : "locked", title: t(`opp.case.step.${step.id}`), detail: t(step.id === "quote" ? "opp.case.step.quote.new" : `opp.case.step.${step.id}.later`) }));
  const goTo = (id: string) => {
    const target = document.querySelector<HTMLElement>(STEP_TARGET[id] ?? "");
    if (!target) return;
    target.scrollIntoView({ block: "start", behavior: "smooth" });
    target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  };
  return (
    <div ref={root} className="opp-case" data-opp-case={selected ?? ""} data-opp-case-creating={creating ? "true" : undefined}>
      {selected ? <StepSequence steps={steps} label={t("opp.case.steps")} onSelect={goTo} className="opp-case-steps" /> : creating ? <StepSequence steps={neutralSteps} label={t("opp.case.steps")} className="opp-case-steps" /> : null}
      <RegasAuctionPanel t={words} language={language} canWrite={canWrite} />
    </div>
  );
}
