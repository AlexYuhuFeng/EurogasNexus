/**
 * The regas case's contract: what kind it is, the question it leaves open, the figures it still
 * needs, both parties' accounts (the desk and the cargo owner), what a day late or early does,
 * the exchange exposure on the cargo payment, the risks the desk keeps, the send-out profile and
 * the owner's statement. The server computes every figure; this only shows them and sends back
 * what the trader enters. Nothing here bids, nominates, invoices or hedges (AGENTS.md rule 8).
 */
import { useMemo, useState } from "react";

import { api } from "@/api/client";
import type { RegasAnswerDTO, RegasCaseBody, RegasCaseDTO, RegasContractTerms, RegasPartiesDTO } from "@/api/regasAuction";
import { shownDecimal } from "@/app/model/dealCaptureModel";
import { contractBlanks, contractRoleLabel, hasOwnerStatement, paysRemuneration, slotDays, windowMove, withContractTerm, withProfile } from "@/app/model/regasAuctionModel";
import { Button, DataGrid, Field, StatusBadge, type DataGridColumn } from "@/components/ui";

type Translate = (key: string, options?: Record<string, unknown>) => string;

export function RegasContractSection({
  item,
  answer,
  t,
  language,
  editable,
  busy,
  save,
  onError,
}: {
  item: RegasCaseDTO;
  answer: RegasAnswerDTO;
  t: Translate;
  language: string;
  editable: boolean;
  busy: boolean;
  save: (change: (body: RegasCaseBody) => RegasCaseBody) => void;
  onError: (message: string) => void;
}) {
  const contract = answer.contract;
  const terms = (item.inputs?.contract ?? null) as RegasContractTerms | null;
  const blanks = contractBlanks(terms);
  const [entries, setEntries] = useState<Record<string, string>>({});
  // The fee column and the owner statement follow what the server decides on (the desk buys the
  // cargo or not, the contract pays a remuneration or not), never the role's label.
  const remunerated = paysRemuneration(contract);
  const ownerStatement = hasOwnerStatement(contract);
  const moved = windowMove(answer.timing);
  const currency = answer.currency;
  // Measured against the cargo owner's minimum, the reference slot price is a contractual term.
  const ownerMeasured = contract?.bid_limit?.measured_against === "owner";
  const columns = useMemo<DataGridColumn<RegasPartiesDTO>[]>(() => [
    { id: "at", header: t("regas.contract.at"), value: (row) => row.at, rowHeader: true, render: (row) => t(row.at === "max_bid" && ownerMeasured ? "regas.contract.at_contract_limit" : `regas.contract.at_${row.at}`) },
    { id: "slot", header: t("regas.contract.slot_cost"), unit: currency, type: "number", value: (row) => Number(row.slot_cost), format: (_v, row) => shownDecimal(row.slot_cost, language, 0) },
    { id: "desk", header: t("regas.contract.desk"), unit: currency, type: "number", value: (row) => Number(row.desk.total), format: (_v, row) => shownDecimal(row.desk.total, language, 0), cellTitle: (row) => `${shownDecimal(row.desk.per_mwh, language, 3)} ${currency}/MWh` },
    { id: "owner", header: t("regas.contract.owner"), unit: currency, type: "number", value: (row) => Number(row.owner.total), format: (_v, row) => shownDecimal(row.owner.total, language, 0), cellTitle: (row) => `${shownDecimal(row.owner.per_mwh, language, 3)} ${currency}/MWh` },
    ...(remunerated ? [{ id: "fee", header: t("regas.contract.remuneration"), unit: currency, type: "number" as const, value: (row: RegasPartiesDTO) => Number(row.remuneration), format: (_v: unknown, row: RegasPartiesDTO) => shownDecimal(row.remuneration, language, 0) }] : []),
  ], [t, language, currency, remunerated, ownerMeasured]);
  if (!contract) return null;
  const money = (value: string | null | undefined) => shownDecimal(value ?? null, language, 0);

  return (
    <section className="trader-panel" aria-labelledby={`regas-contract-${item.case_id}`} data-regas-contract={contract.role}>
      <div className="trader-panel-head">
        <h2 id={`regas-contract-${item.case_id}`}>{t("regas.contract.title")}</h2>
        <span className="trader-meta">
          {contract.name}
          {contract.role ? ` · ${contractRoleLabel(contract.role, t)}` : ""}
          {contract.carried_over ? ` · ${t("regas.contract.carried_over")}` : ""}
        </span>
      </div>
      <div className="trader-panel-body">
        {answer.question && (
          <div role="group" aria-label={t("regas.contract.question")} data-regas-question={answer.question.key}>
            <p><StatusBadge tone="watch">{t(`regas.state.${answer.state}`)}</StatusBadge> {answer.question.text}</p>
            {editable && terms && answer.question.options.length > 0 && (
              <div className="desk-actions">
                {answer.question.options.map((option) => (
                  <Button key={option.value} size="sm" variant="secondary" disabled={busy} onClick={() => save((body) => withContractTerm(body, terms, ["bid_limit", "measured_against"], option.value))}>
                    {option.label}
                  </Button>
                ))}
              </div>
            )}
          </div>
        )}

        {blanks.length > 0 && (
          <>
            <h3>{t("regas.contract.blanks")}</h3>
            <p className="trader-muted">{t("regas.contract.blanks_lead")}</p>
            <div className="ds-form-grid" data-regas-contract-blanks={blanks.length}>
              {blanks.map((blank) => {
                const id = blank.path.join(".");
                return (
                  <Field key={id} label={blank.label}>
                    <span className="regas-inline">
                      <input inputMode="decimal" disabled={!editable} value={entries[id] ?? ""} onChange={(event) => setEntries({ ...entries, [id]: event.target.value })} />
                      {editable && terms && (
                        <Button size="sm" variant="secondary" disabled={busy || !(entries[id] ?? "").trim()} onClick={() => save((body) => withContractTerm(body, terms, blank.path, entries[id] ?? ""))}>
                          {t("regas.save")}
                        </Button>
                      )}
                    </span>
                  </Field>
                );
              })}
            </div>
          </>
        )}

        {(answer.parties ?? []).length > 0 && (
          <>
            <h3>{t("regas.contract.parties")}</h3>
            <DataGrid
              id="regas-parties"
              label={t("regas.contract.parties")}
              columns={columns}
              rows={answer.parties ?? []}
              rowKey={(row) => row.at}
              density="compact"
              rowAttributes={(row) => ({ "data-record": "regas-party-row", "data-at": row.at })}
            />
          </>
        )}

        {answer.timing && (
          <p className="trader-foot" data-regas-timing="">
            {t("regas.contract.timing", {
              late: money(answer.timing.per_day_late.max_bid),
              early: money(answer.timing.per_day_early.max_bid),
              desk_late: money(answer.timing.per_day_late.desk),
              owner_late: money(answer.timing.per_day_late.owner),
              currency: answer.currency,
            })}
            {answer.timing.late_leaves_window || answer.timing.early_leaves_window ? ` ${t("regas.contract.timing_window", { first: answer.timing.window?.first_day ?? "", last: answer.timing.window?.last_day ?? "" })}` : ""}
          </p>
        )}

        {moved && (
          <p className="trader-degraded" data-regas-window-moved={moved.count}>
            {t(moved.late ? "regas.contract.window_late" : "regas.contract.window_early", { count: moved.count, edge: moved.edge })}
          </p>
        )}

        {answer.fx && (
          <p className="trader-foot" data-regas-fx="">
            {t("regas.contract.fx", {
              payment: money(answer.fx.payment),
              open: money(answer.fx.open),
              currency: answer.fx.currency,
              per_pct: money(answer.fx.per_one_pct),
              hub_currency: answer.currency,
            })}{" "}
            {answer.fx.statement}
          </p>
        )}

        {(answer.risks ?? []).length > 0 && (
          <>
            <h3>{t("regas.contract.risks")}</h3>
            <ul className="regas-assumptions">
              {(answer.risks ?? []).map((risk) => <li key={risk.key}>{risk.text}</li>)}
            </ul>
          </>
        )}

        <SendOutProfile item={item} answer={answer} t={t} editable={editable} busy={busy} save={save} />

        {ownerStatement && (
          <span className="regas-inline" role="group" aria-label={t("regas.contract.owner_statement")}>
            <span className="trader-meta">{t("regas.contract.owner_statement")}</span>
            {(["en", "zh-CN"] as const).map((lang) =>
              (["pdf", "xlsx"] as const).map((format) => (
                <Button key={`${lang}-${format}`} size="sm" variant="quiet" onClick={() => api.downloadRegasOwnerStatement(item.case_id, lang, format).catch((caught) => onError(caught instanceof Error ? caught.message : String(caught)))}>
                  {t(`regas.report.${format}`)} {lang === "en" ? "EN" : "中文"}
                </Button>
              )),
            )}
          </span>
        )}
      </div>
    </section>
  );
}

/** The send-out per day, entered as MWh: the server checks it adds up to the slot and keeps
 *  each day within the terminal's minimum and maximum. */
function SendOutProfile({ item, answer, t, editable, busy, save }: { item: RegasCaseDTO; answer: RegasAnswerDTO; t: Translate; editable: boolean; busy: boolean; save: (change: (body: RegasCaseBody) => RegasCaseBody) => void }) {
  const days = slotDays(answer.slot.first_day, answer.slot.last_day);
  const stored = item.inputs?.profile;
  const [mwh, setMwh] = useState<string[]>(() => days.map((_day, index) => stored?.mwh?.[index] ?? ""));
  const [minimum, setMinimum] = useState(stored?.limits?.min_mwh_d?.value ?? "");
  const [maximum, setMaximum] = useState(stored?.limits?.max_mwh_d?.value ?? "");
  if (!editable && !stored?.mwh) return null;
  return (
    <details className="scope-fold" data-regas-profile="">
      <summary>{t("regas.profile.title", { energy: answer.slot.energy_mwh ?? "–" })}</summary>
      <div className="ds-form-grid">
        {days.map((day, index) => (
          <Field key={day} label={day}>
            <input inputMode="decimal" disabled={!editable} value={mwh[index] ?? ""} onChange={(event) => setMwh(mwh.map((value, at) => (at === index ? event.target.value : value)))} data-regas-profile-day={day} />
          </Field>
        ))}
        <Field label={t("regas.profile.minimum")}><input inputMode="decimal" disabled={!editable} value={minimum} onChange={(event) => setMinimum(event.target.value)} /></Field>
        <Field label={t("regas.profile.maximum")}><input inputMode="decimal" disabled={!editable} value={maximum} onChange={(event) => setMaximum(event.target.value)} /></Field>
        {editable && (
          <div className="ds-form-grid-action desk-actions">
            <Button size="sm" variant="secondary" disabled={busy || mwh.some((value) => !value.trim())} onClick={() => save((body) => withProfile(body, mwh, minimum, maximum))} data-regas-profile-save="">
              {t("regas.save")}
            </Button>
          </div>
        )}
      </div>
      <p className="trader-muted">{t("regas.profile.lead")}</p>
    </details>
  );
}
