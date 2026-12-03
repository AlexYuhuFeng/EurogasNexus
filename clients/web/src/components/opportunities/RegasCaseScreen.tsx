/**
 * A slot auction or cargo quote case, opened from the Opportunities list (web client design):
 * the steps Quote, Netback and Outcome above the case, and the case itself.
 *
 * The case is the existing regas auction desk (`RegasAuctionPanel`), re-homed, not rewritten: its
 * reads, writes and API contract are unchanged. Two things change around it, both here:
 *
 * - **Wording.** Two reference figures: the price at target margin (the API's maximum bid, which
 *   includes the desk margin) and the break-even slot price (zero margin; not held by the API, so
 *   shown as "not held"). Neither is a maximum or a limit, and nothing says "stop" (`caseWords`). The panel's own keys stay
 *   as they are; this wrapper answers a handful of them with the design's words.
 * - **Tone.** The answer's state badge is neutral whatever its sign (`.opp-case` in
 *   opportunities-screen.css): a negative room is "not viable at this level", not an alarm.
 *
 * Nothing here bids (AGENTS rule 8): a trader bids on the terminal's platform.
 */
import { useEffect, useMemo, useState } from "react";

import { api } from "@/api/client";
import type { RegasCaseAnswerDTO, RegasCasesDTO } from "@/api/regasAuction";
import { readKey, useCachedRead } from "@/app/data/readCache";
import { StepSequence, type StepItem } from "@/components/ui";
import { RegasAuctionPanel } from "@/components/RegasAuctionPanel";
import { caseReferences, caseSteps, CASE_WORDS } from "@/app/model/regasCaseModel";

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
  useEffect(() => {
    const follow = () => setCaseId(openCaseId());
    window.addEventListener("popstate", follow);
    // The panel writes `auction=` with replaceState when a case is chosen in its list.
    const timer = window.setInterval(follow, 500);
    return () => {
      window.removeEventListener("popstate", follow);
      window.clearInterval(timer);
    };
  }, []);
  const cases = list.data?.cases ?? [];
  const selected = caseId ?? cases.find((item) => item.state === "open")?.case_id ?? cases[0]?.case_id ?? null;
  const read = useCachedRead<RegasCaseAnswerDTO>(selected ? readKey(`/desk/regas-auctions/${selected}`) : null, (signal) => api.regasAuction(selected!, { signal }).then((r) => r.data));
  const steps: StepItem[] = caseSteps(read.data ?? null).map((step) => ({
    id: step.id,
    state: step.state,
    title: t(`opp.case.step.${step.id}`),
    detail: t(`opp.case.step.${step.id}.${step.detail}`),
  }));
  const refs = caseReferences(read.data ?? null);
  const goTo = (id: string) => {
    const target = document.querySelector<HTMLElement>(STEP_TARGET[id] ?? "");
    if (!target) return;
    target.scrollIntoView({ block: "start", behavior: "smooth" });
    target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  };
  return (
    <div className="opp-case" data-opp-case={selected ?? ""}>
      {selected ? <StepSequence steps={steps} label={t("opp.case.steps")} onSelect={goTo} className="opp-case-steps" /> : null}
      {selected && refs.targetPrice ? (
        <dl className="opp-case-refs" aria-label={t("opp.case.references")}>
          <div>
            <dt>{t("opp.case.ref_target")}</dt>
            <dd>
              <span className="num">{refs.targetPrice}</span> <span className="nx-unit">{refs.unit}</span>{" "}
              <span className="nx-quiet">{t("opp.case.ref_target_note")}</span>
            </dd>
          </div>
          <div>
            <dt>{t("opp.case.ref_break_even")}</dt>
            <dd>
              <span className="nx-nosrc">{t("opp.case.not_held")}</span> <span className="nx-quiet">{t("opp.case.ref_break_even_note")}</span>
            </dd>
          </div>
        </dl>
      ) : null}
      <RegasAuctionPanel t={words} language={language} canWrite={canWrite} />
      <p className="nx-quiet opp-case-foot">{t("opp.case.never_bids")}</p>
    </div>
  );
}
