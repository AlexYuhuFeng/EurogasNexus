/**
 * Terminal marine rules on the LNG terminal tariff register (Admin → Connectors → Access): what
 * each terminal's published access code or marine rules state about berthing, entered by hand,
 * reviewed by a second person, and the berth position the sea forecast is read at (AGENTS.md
 * rules 9, 17, 19).
 *
 * The register is one home for what the firm keeps by hand about a terminal, so this lives with
 * the tariff register rather than on a page of its own. Per terminal: the rules in force (held
 * once reviewed, indicative while a candidate), candidate versions with a review action, and
 * the review-due date (overdue is said plainly). A new version is entered here with its source
 * document and, optionally, the berth position with its own public source; both are marked
 * kept by hand. The server decides who may enter and review and refuses the enterer's own
 * review (four eyes); this only explains it (rule 7). The product never fetches the documents.
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError, getLngTerminalMarineRules, putLngTerminalMarineRules, reviewLngTerminalMarineRules } from "@/api/client";
import type { LngMilpMarineRulesDTO, LngMilpMarineRulesRegisterDTO } from "@/api/quantApi";
import {
  buildMarineRulesBody,
  EMPTY_FORM,
  groupByTerminal,
  reviewAvailability,
  WINDOW_KINDS,
  type FormProblem,
  type MarineRulesForm,
  type TerminalRules,
} from "@/app/model/lngMarineRules";
import { Button, Fold, PeriodPicker, StatusBadge } from "@/components/ui";
import { useApiStore } from "@/stores/api";

type Translate = (key: string, options?: Record<string, unknown>) => string;

function figure(value: number | null, unit: string): string | null {
  return value === null ? null : `${value} ${unit}`;
}

/** The limits and times a document states, in the terminal's own units; what it does not state is left out. */
function statedFigures(rule: LngMilpMarineRulesDTO, t: Translate): string {
  const parts = [
    t(`lng_marine.window.${rule.window_kind}`),
    figure(rule.slot_days, t("lng_marine.unit_days")),
    rule.tides_per_slot === null ? null : t("lng_marine.tides", { count: rule.tides_per_slot }),
    figure(rule.tidal_hours_around_high_water, t("lng_marine.unit_hours_hw")),
    figure(rule.wind_limit_kn, "kn"),
    figure(rule.wave_limit_hs_m, "m Hs"),
    figure(rule.visibility_limit_m, "m"),
  ];
  return parts.filter(Boolean).join(" · ");
}

function RuleLine({
  rule,
  t,
  action,
}: {
  readonly rule: LngMilpMarineRulesDTO;
  readonly t: Translate;
  readonly action?: React.ReactNode;
}) {
  const reviewed = rule.review_status === "REVIEWED";
  return (
    <li data-record="lng-marine-rule" data-review-status={rule.review_status} data-in-force={rule.in_force ? "true" : "false"}>
      <span>{statedFigures(rule, t)}</span>
      <StatusBadge tone={reviewed ? "ok" : "watch"}>
        {t(reviewed ? "lng_marine.status.reviewed" : "lng_marine.status.candidate")}
      </StatusBadge>
      {rule.review_overdue ? (
        <StatusBadge tone="breach">{t("lng_marine.review_overdue", { date: rule.review_due_on })}</StatusBadge>
      ) : (
        <span className="muted">{t("lng_marine.review_due", { date: rule.review_due_on })}</span>
      )}
      <span className="muted">{t("lng_marine.kept_by_hand")}</span>
      <a href={rule.document_url} target="_blank" rel="noreferrer">
        {rule.document_title}
      </a>
      <span className="muted">
        {t("lng_marine.entered_by", { name: rule.recorded_by })}
        {rule.reviewed_by ? ` · ${t("lng_marine.reviewed_by", { name: rule.reviewed_by })}` : ""}
      </span>
      {rule.berth_latitude !== null && rule.berth_longitude !== null && (
        <span className="muted" data-marine-position>
          {t(rule.position_in_use ? "lng_marine.position_used" : "lng_marine.position_not_used", {
            lat: rule.berth_latitude,
            lon: rule.berth_longitude,
            title: rule.position_source_title ?? "",
            date: rule.position_source_date ?? "",
          })}
          {rule.position_source_url && (
            <>
              {" "}
              <a href={rule.position_source_url} target="_blank" rel="noreferrer">
                {t("lng_marine.position_source")}
              </a>
            </>
          )}
        </span>
      )}
      {action}
    </li>
  );
}

const FIELD_LABEL: Record<keyof MarineRulesForm, string> = {
  terminalId: "terminal",
  windowKind: "window",
  slotDays: "slot_days",
  tidesPerSlot: "tides_per_slot",
  tidalHours: "tidal_hours",
  windKn: "wind",
  waveM: "wave",
  visibilityM: "visibility",
  documentTitle: "document_title",
  documentUrl: "document_url",
  documentIssuedOn: "document_issued_on",
  effectiveFrom: "effective_from",
  note: "note",
  reviewDueOn: "review_due_on",
  berthLatitude: "berth_latitude",
  berthLongitude: "berth_longitude",
  positionTitle: "position_title",
  positionUrl: "position_url",
  positionDate: "position_date",
};

function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

export function LngMarineRulesSection({ t }: { readonly t: Translate }) {
  const currentUser = useApiStore((state) => state.currentUser);
  const permissions = useMemo(() => currentUser?.permissions ?? [], [currentUser]);
  const principalId = currentUser?.principal_id ?? null;
  const canOperate = permissions.includes("source.run");
  const [view, setView] = useState<LngMilpMarineRulesRegisterDTO | null>(null);
  const [failed, setFailed] = useState(false);
  const [form, setForm] = useState<MarineRulesForm>(EMPTY_FORM);
  const [problems, setProblems] = useState<FormProblem[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setView((await getLngTerminalMarineRules()).data);
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  const refused = (error: unknown, fallback: string): string => {
    const detail = error instanceof ApiError ? (error.detail as { code?: string; message?: string } | null) : null;
    if (detail?.code === "four_eyes") return t("lng_marine.four_eyes");
    return detail?.message ? `${t(fallback)} ${detail.message}` : t(fallback);
  };

  const review = async (rule: LngMilpMarineRulesDTO) => {
    setBusy(true);
    setMessage(null);
    try {
      await reviewLngTerminalMarineRules(rule.rule_id);
      await load();
    } catch (error) {
      setMessage(refused(error, "lng_marine.review_failed"));
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    const built = buildMarineRulesBody(form, todayIso());
    setProblems(built.problems);
    setMessage(null);
    if (built.body === null) return;
    setBusy(true);
    try {
      await putLngTerminalMarineRules(form.terminalId, built.body);
      setForm(EMPTY_FORM);
      setMessage(t("lng_marine.saved"));
      await load();
    } catch (error) {
      setMessage(refused(error, "lng_marine.save_failed"));
    } finally {
      setBusy(false);
    }
  };

  const reviewAction = (rule: LngMilpMarineRulesDTO) => {
    const state = reviewAvailability(rule, principalId, permissions);
    if (state === "reviewed") return null;
    if (state === "can_review") {
      return (
        <Button size="sm" variant="secondary" disabled={busy} onClick={() => void review(rule)}>
          {t("lng_marine.review")}
        </Button>
      );
    }
    return (
      <span className="muted" data-marine-review-blocked={state}>
        {t(state === "own_entry" ? "lng_marine.review_own_entry" : "lng_marine.review_no_permission")}
      </span>
    );
  };

  const set = (field: keyof MarineRulesForm) => (value: string) => setForm((prev) => ({ ...prev, [field]: value }));
  const problemOf = (field: keyof MarineRulesForm) => problems.find((problem) => problem.field === field);
  const input = (field: keyof MarineRulesForm, options: { type?: string; maxLength?: number; hint?: string } = {}) => {
    const problem = problemOf(field);
    const id = `lng-marine-${FIELD_LABEL[field]}`;
    return (
      <div className="lng-marine-field" key={field}>
        <label className="field-label" htmlFor={id}>
          {t(`lng_marine.field.${FIELD_LABEL[field]}`)}
        </label>
        {options.type === "date" ? (
          <PeriodPicker
            id={id}
            label={t(`lng_marine.field.${FIELD_LABEL[field]}`)}
            value={form[field]}
            clearable
            onChange={set(field)}
          />
        ) : (
          <input
            id={id}
            type="text"
            value={form[field]}
            maxLength={options.maxLength}
            aria-invalid={problem ? true : undefined}
            onChange={(event) => set(field)(event.target.value)}
          />
        )}
        {options.hint && <span className="muted">{options.hint}</span>}
        {problem && (
          <span className="lng-marine-problem" role="alert">
            {t(`lng_marine.problem.${problem.code}`)}
          </span>
        )}
      </div>
    );
  };

  if (failed && !view) {
    return (
      <div data-record="lng-marine-rules">
        <h3 className="lng-tariff-subhead">{t("lng_marine.title")}</h3>
        <p className="muted">{t("lng_marine.read_failed")}</p>
      </div>
    );
  }

  const groups = view ? groupByTerminal(view) : { held: [], withoutRules: [] };
  return (
    <div data-record="lng-marine-rules" className="lng-marine-rules">
      <h3 className="lng-tariff-subhead">{t("lng_marine.title")}</h3>
      <p className="muted">{t("lng_marine.intro")}</p>
      {view && groups.held.length === 0 && <p className="muted" data-empty-state="lng-marine-rules">{t("lng_marine.empty")}</p>}
      {groups.held.map((group: TerminalRules) => (
        <section key={group.terminal.terminal_id} className="lng-marine-terminal" data-record="lng-marine-terminal" data-terminal-id={group.terminal.terminal_id}>
          <h4>
            {group.terminal.name}
            {group.reviewOverdue && <StatusBadge tone="breach">{t("lng_marine.overdue_badge")}</StatusBadge>}
          </h4>
          <p className="muted">{t("lng_marine.in_force")}</p>
          <ul className="lng-marine-rules-list">
            {group.inForce ? (
              <RuleLine rule={group.inForce} t={t} action={reviewAction(group.inForce)} />
            ) : (
              <li className="muted">{t("lng_marine.none_in_force")}</li>
            )}
          </ul>
          {group.candidates.length > 0 && (
            <>
              <p className="muted">{t("lng_marine.candidates", { count: group.candidates.length })}</p>
              <ul className="lng-marine-rules-list">
                {group.candidates.map((rule) => (
                  <RuleLine key={rule.rule_id} rule={rule} t={t} action={reviewAction(rule)} />
                ))}
              </ul>
            </>
          )}
          {group.earlier.length > 0 && (
            <Fold quiet summary={t("lng_marine.earlier")} meta={group.earlier.length}>
              <ul className="lng-marine-rules-list">
                {group.earlier.map((rule) => (
                  <RuleLine key={rule.rule_id} rule={rule} t={t} />
                ))}
              </ul>
            </Fold>
          )}
        </section>
      ))}
      {groups.withoutRules.length > 0 && (
        <p className="muted" data-marine-without-rules>
          {t("lng_marine.without_rules", { terminals: groups.withoutRules.map((terminal) => terminal.name).join(", ") })}
        </p>
      )}
      {view && !canOperate && <p className="muted">{t("lng_marine.ask_operator")}</p>}
      {view && canOperate && (
        <Fold quiet summary={t("lng_marine.enter")} meta={t("lng_marine.kept_by_hand")}>
          <form
            className="lng-marine-form"
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              void save();
            }}
          >
            <div className="lng-marine-field">
              <label className="field-label" htmlFor="lng-marine-terminal">
                {t("lng_marine.field.terminal")}
              </label>
              <select
                id="lng-marine-terminal"
                value={form.terminalId}
                aria-invalid={problemOf("terminalId") ? true : undefined}
                onChange={(event) => set("terminalId")(event.target.value)}
              >
                <option value="">{t("lng_marine.choose_terminal")}</option>
                {view.terminals.map((terminal) => (
                  <option key={terminal.terminal_id} value={terminal.terminal_id}>
                    {terminal.name}
                  </option>
                ))}
              </select>
              {problemOf("terminalId") && <span className="lng-marine-problem" role="alert">{t("lng_marine.problem.required")}</span>}
            </div>
            <div className="lng-marine-field">
              <label className="field-label" htmlFor="lng-marine-window">
                {t("lng_marine.field.window")}
              </label>
              <select
                id="lng-marine-window"
                value={form.windowKind}
                aria-invalid={problemOf("windowKind") ? true : undefined}
                onChange={(event) => set("windowKind")(event.target.value)}
              >
                <option value="">{t("lng_marine.choose_window")}</option>
                {WINDOW_KINDS.map((kind) => (
                  <option key={kind} value={kind}>
                    {t(`lng_marine.window.${kind}`)}
                  </option>
                ))}
              </select>
              {problemOf("windowKind") && <span className="lng-marine-problem" role="alert">{t("lng_marine.problem.required")}</span>}
            </div>
            {input("slotDays", { hint: t("lng_marine.unit_days") })}
            {input("tidesPerSlot")}
            {input("tidalHours", { hint: t("lng_marine.unit_hours_hw") })}
            {input("windKn", { hint: "kn" })}
            {input("waveM", { hint: "m Hs" })}
            {input("visibilityM", { hint: "m" })}
            {input("documentTitle", { maxLength: 256 })}
            {input("documentUrl", { maxLength: 500, hint: t("lng_marine.url_reference") })}
            {input("documentIssuedOn", { type: "date" })}
            {input("effectiveFrom", { type: "date" })}
            {input("reviewDueOn", { type: "date", hint: t("lng_marine.review_due_hint") })}
            {input("note", { maxLength: 400 })}
            <fieldset className="lng-marine-position">
              <legend>{t("lng_marine.position_legend")}</legend>
              <p className="muted">{t("lng_marine.position_help")}</p>
              {input("berthLatitude", { hint: "°N" })}
              {input("berthLongitude", { hint: "°E" })}
              {input("positionTitle", { maxLength: 256 })}
              {input("positionUrl", { maxLength: 500, hint: t("lng_marine.url_reference") })}
              {input("positionDate", { type: "date" })}
            </fieldset>
            <div className="lng-tariff-actions">
              <Button type="submit" disabled={busy}>
                {t("lng_marine.save")}
              </Button>
              <Button variant="quiet" disabled={busy} onClick={() => { setForm(EMPTY_FORM); setProblems([]); }}>
                {t("lng_marine.clear")}
              </Button>
            </div>
          </form>
        </Fold>
      )}
      {message && (
        <p className="lng-tariff-message" role="status">
          {message}
        </p>
      )}
    </div>
  );
}
