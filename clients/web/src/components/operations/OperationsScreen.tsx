/**
 * Operations (key 2, web client design stage 2): one rolling timeline of every physical flow,
 * whatever its source, for today's gas day and the days after it. Scheduling and nominations are
 * one process across this gas day and the next: beach entry, terminal send-out, storage, the
 * schedule and hub trades are lines of one table, grouped by hub, each in the hub's desk unit.
 *
 * - **Flows by day**: per hub, every flow with its quantity per gas day (+ into the hub, − out),
 *   its status on today's and tomorrow's gas day (to instruct, instructed, confirmed by the
 *   scheduling agent, changed) and the capacity held against it; the hub's balance per day with
 *   what is still to sell or buy and what leaving it would cost at cash-out.
 * - **Next deadlines**: what must be instructed by when, in each hub's own zone.
 * - **Instruction sheet**: one sheet per gas day to the scheduling agent, prepared from the
 *   lines; the trader copies or downloads it, sends it through the agent's own channel, then
 *   records it as sent and, when the agent confirms, as confirmed.
 * - **Capacity**: the capacity the firm holds against the flows through each facility.
 *
 * Nothing here nominates, books capacity or sends anything (AGENTS.md rule 8). Reads:
 * `/api/desk/operations/timeline` (the flows, balances, cut-offs and statuses),
 * `/api/capacity/bookings` (capacity held) and, from a cargo line, `/api/lng/cargoes/{id}/plan`.
 * Writes: `POST /api/desk/gas-day/status` only, and only with `gas_day.record`.
 */
import { useEffect, useMemo, useState } from "react";

import { api, type CargoPlanDTO, type CapacityBookingDTO, type MarketQuoteDTO, type OperationsHubDTO, type OperationsRowDTO, type OperationsTimelineDTO } from "@/api/client";
import { readKey, useCachedRead } from "@/app/data/readCache";
import { capacityBookingsKey, OPERATIONS_FRESH_MS, operationsTimelineKey, readCapacityBookings, readOperationsTimeline } from "@/app/data/landingPrefetch";
import {
  balanceWord,
  canRecordStatus,
  capacityLines,
  cellWord,
  DAYS_SHOWN,
  deadlineLines,
  defaultSheetDay,
  filterRows,
  instructionSheet,
  linesToRecord,
  moneyText,
  opsState,
  provisionalDays,
  quantityText,
  recordStep,
  rowCapacity,
  sheetTable,
  SOURCE_FILTERS,
  statusWord,
  visibleDays,
  wordTone,
  type CapacityLine,
  type DeadlineLine,
  type InstructionSheet,
  type OpsLayout,
  type SourceFilter,
} from "@/app/model/operationsModel";
import { screenLayout } from "@/app/model/opportunitiesScreenModel";
import { deskDay } from "@/app/time/timeFormat";
import { formatMeasure } from "@/app/time/valueFormat";
import { clockText, countdown, deskTimeZone, zonedClock, UK_TIME_ZONE, type CountdownWords } from "@/components/ui/countdownModel";
import { Button, CopyExcelButton, Icon, Drawer, NoSource, Segmented, Skeleton, StepSequence, useCountdownWords, showToast } from "@/components/ui";
import { SimulatedScope, simulatedScopeOf, useSimulatedPills } from "@/components/ui/SimulatedScope";
import { useFitHeight } from "@/components/TraderScreen";
import { MARKET_TIME_ZONE } from "@/app/time/timeFormat";

type Translate = (key: string, options?: Record<string, unknown>) => string;

/** Where a line of the screen sends the trader (the shell does the move). */
export type OpsTarget = { kind: "contracts" } | { kind: "storage" } | { kind: "book" } | { kind: "opportunities" };

export interface OperationsScreenProps {
  t: Translate;
  nowMs: number;
  permissions: readonly string[] | null | undefined;
  /** The desk's quotes (the shell's store): a send-out day's value at its hub's price. */
  quotes: readonly MarketQuoteDTO[];
  compact?: boolean;
  onOpen: (target: OpsTarget) => void;
}


function useLayout(): OpsLayout {
  const read = () => (typeof window === "undefined" ? "wide" : screenLayout(window.innerWidth));
  const [layout, setLayout] = useState<OpsLayout>(read);
  useEffect(() => {
    const onResize = () => setLayout(read());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  return layout;
}

/** Whole rows only: deadlines and sheet lines shown at each width, the rest counted ("N more"). */
const DEADLINES_SHOWN: Readonly<Record<OpsLayout, number>> = { ultra: 8, wide: 4, desk: 4, tablet: 5, phone: 3 };
const SHEET_LINES_SHOWN: Readonly<Record<OpsLayout, number>> = { ultra: 9, wide: 5, desk: 4, tablet: 6, phone: 4 };

type DrawerState = { kind: "line"; hub: OperationsHubDTO; row: OperationsRowDTO } | { kind: "cargo"; hub: OperationsHubDTO; row: OperationsRowDTO } | { kind: "sheet" } | null;

export function OperationsScreen({ t, nowMs, permissions, quotes, compact = false, onOpen }: OperationsScreenProps) {
  const layout = useLayout();
  const words = useCountdownWords();
  // The same keys and reads as the sign-in prefetch (landingPrefetch.ts): one request, kept.
  const timeline = useCachedRead<OperationsTimelineDTO>(operationsTimelineKey(), readOperationsTimeline, { freshMs: OPERATIONS_FRESH_MS });
  const bookings = useCachedRead<{ rows: CapacityBookingDTO[] }>(capacityBookingsKey(), readCapacityBookings, { freshMs: OPERATIONS_FRESH_MS });
  const data = timeline.data;
  const state = opsState(timeline);
  const canRecord = canRecordStatus(permissions);
  const [start, setStart] = useState(0);
  const [filter, setFilter] = useState<SourceFilter>("all");
  const [drawer, setDrawer] = useState<DrawerState>(null);
  const [sheetDay, setSheetDay] = useState<string | null>(null);
  const shownCount = DAYS_SHOWN[layout];
  const days = visibleDays(data, start, shownCount);
  const tracked = (data?.days ?? []).filter((day) => day.tracked).map((day) => day.gas_day);
  const chosenSheetDay = sheetDay && tracked.includes(sheetDay) ? sheetDay : defaultSheetDay(data);
  const sheet = useMemo(() => (chosenSheetDay ? instructionSheet(data, chosenSheetDay) : null), [data, chosenSheetDay]);
  const deadlines = useMemo(() => deadlineLines(data, nowMs), [data, nowMs]);
  const next = deadlines.find((line) => !line.passed) ?? null;
  const capacityDay = tracked[1] ?? tracked[0] ?? null;
  const capacity = useMemo(() => (capacityDay ? capacityLines(data, bookings.data?.rows ?? [], capacityDay) : []), [data, bookings.data, capacityDay]);
  const flags = (data?.hubs ?? []).flatMap((hub) => hub.rows.flatMap((row) => Object.values(row.days).map((cell) => cell.simulated)));
  const scope = simulatedScopeOf(flags);
  const asOf = data ? Date.parse(data.as_of_utc) : NaN;
  const ageMinutes = Number.isFinite(asOf) ? Math.max(0, Math.floor((nowMs - asOf) / 60_000)) : 0;
  const fitRef = useFitHeight(layout === "ultra" || layout === "wide" || layout === "desk");
  const glance = layout === "tablet" || layout === "phone";

  const asOfText = Number.isFinite(asOf)
    ? t("ops.as_of", { cet: clockText(asOf, nowMs, MARKET_TIME_ZONE, words), uk: clockText(asOf, nowMs, UK_TIME_ZONE, words) })
    : "";

  const notice =
    state === "stale" ? (
      <p className="nx-errline ops-stale-line" role="status" data-ops-stale="">
        <span>{t("ops.stale", { time: asOfText, age: words.minutes(ageMinutes) })}</span>
        <Button size="sm" variant="quiet" onClick={timeline.refresh}>{t("opp.retry")}</Button>
      </p>
    ) : null;

  const toolbar = (
    <div className="ops-toolbar" data-ops-toolbar="">
      {glance ? null : (
        <>
          {days.length === 0 ? null : <span className="ops-pager">
            <Button size="sm" variant="quiet" aria-label={t("ops.days.earlier")} title={t("ops.days.earlier")} disabled={start === 0} onClick={() => setStart((value) => Math.max(0, value - 1))}><Icon name="chevron-left" size="sm" /></Button>
            <span className="ops-pager-label" data-ops-days={days.length}>
              {days[0] ? <strong>{t("ops.days.from", { day: deskDay(days[0].gas_day, true) })}</strong> : null}
              <span className="nx-meta">{t("ops.days.shown", { count: days.length })}</span>
            </span>
            <Button size="sm" variant="quiet" aria-label={t("ops.days.later")} title={t("ops.days.later")} disabled={!data || start + shownCount >= data.days.length} onClick={() => setStart((value) => value + 1)}><Icon name="chevron-right" size="sm" /></Button>
          </span>}
          <Segmented<SourceFilter> label={t("ops.filter.label")} value={filter} onChange={setFilter} options={SOURCE_FILTERS.map((value) => ({ value, label: t(`ops.filter.${value}`) }))} />
        </>
      )}
      <span className="ops-next" data-ops-next="">
        <span className="nx-meta">{t("ops.next.label")}</span>{" "}
        {next ? <NextText line={next} nowMs={nowMs} t={t} words={words} /> : state === "loading" ? <span className="nx-quiet">{t("ops.reading_short")}</span> : state === "error" ? <span className="nx-quiet">{t("ops.next.unknown")}</span> : <span className="nx-quiet">{t("ops.next.none")}</span>}
      </span>
      {/* When stale, the line above states the age once; the toolbar does not repeat it. */}
      {state === "stale" ? null : <span className="nx-meta ops-asof">{asOfText}{timeline.updating ? ` · ${t("ops.updating")}` : ""}</span>}
    </div>
  );

  const flowsPanel = (
    <section className="nx-pnl ops-flows" aria-labelledby="ops-flows-title" data-ops-panel="flows" data-state={state}>
      <header className="nx-ph">
        <h2 id="ops-flows-title">{t("ops.flows.title")}</h2>
        <span className="nx-meta">{t("ops.flows.meta")}</span>
        <span className="nx-ph-actions">
          <CopyExcelButton t={t} tableId="ops-flows" disabled={!data?.populated} getTable={() => flowsTable(data, days.map((day) => day.gas_day), filter, t)} />
        </span>
      </header>
      <div className="nx-pb" tabIndex={0} role="region" aria-labelledby="ops-flows-title">
        {state === "loading" ? (
          <>
            <p className="nx-quiet ops-reading" role="status">{t("ops.reading")}</p>
            <Skeleton rows={8} label={t("ops.reading")} />
          </>
        ) : state === "error" ? (
          <ErrLine text={t("ops.error.timeline")} t={t} onRetry={timeline.refresh} />
        ) : state === "empty" ? (
          <div className="ops-empty" data-ops-empty="">
            <p><strong>{t("ops.empty.title")}</strong></p>
            <p>{t("ops.empty.reason")}</p>
            <p className="ops-empty-actions">
              <Button size="sm" variant="secondary" onClick={() => onOpen({ kind: "contracts" })}>{t("ops.empty.add_contract")}</Button>
              <span className="nx-meta">{t("ops.empty.cargoes")}</span>
            </p>
          </div>
        ) : data ? (
          <SimulatedScope scope={scope} notice={t("ops.all_simulated")}>
            <div className={state === "stale" ? "ops-dim" : undefined}>
              <FlowsTable data={data} days={days} filter={filter} capacity={capacity} capacityDay={capacityDay} t={t} compact={compact} onRow={(hub, row) => setDrawer({ kind: row.cargo_id ? "cargo" : "line", hub, row })} />
            </div>
          </SimulatedScope>
        ) : null}
      </div>
      <footer className="nx-pf"><span>{t("ops.flows.foot")}</span></footer>
    </section>
  );

  const deadlinesPanel = (
    <section className="nx-pnl ops-deadlines" aria-labelledby="ops-deadlines-title" data-ops-panel="deadlines">
      <header className="nx-ph">
        <h2 id="ops-deadlines-title">{t("ops.deadlines.title")}</h2>
        <span className="nx-meta">{t("ops.deadlines.meta")}</span>
      </header>
      <div className="nx-pb" tabIndex={0} role="region" aria-labelledby="ops-deadlines-title">
        {state === "loading" ? (
          <p className="nx-quiet" role="status">{t("ops.reading_short")}</p>
        ) : state === "error" ? (
          <ErrLine text={t("ops.error.deadlines")} t={t} onRetry={timeline.refresh} />
        ) : deadlines.length === 0 ? (
          <p className="nx-quiet">{t("ops.deadlines.none")}</p>
        ) : (
          <DeadlineList lines={deadlines} nowMs={nowMs} t={t} words={words} limit={DEADLINES_SHOWN[layout]} dim={state === "stale"} />
        )}
      </div>
    </section>
  );

  const sheetPanel = (
    <section className="nx-pnl ops-sheet" aria-labelledby="ops-sheet-title" data-ops-panel="sheet" data-stale={state === "stale" ? "true" : undefined}>
      <header className="nx-ph">
        <h2 id="ops-sheet-title">{chosenSheetDay ? t("ops.sheet.title", { day: deskDay(chosenSheetDay) }) : t("ops.sheet.title_none")}</h2>
      </header>
      <div className="nx-pb ops-sheet-pb">
        {tracked.length > 1 ? (
          <div className="ops-sheet-day">
            <Segmented<string> label={t("ops.sheet.day")} value={chosenSheetDay} onChange={setSheetDay} options={tracked.map((day, index) => ({ value: day, label: `${index === 0 ? t("ops.sheet.today_short") : t("ops.sheet.tomorrow_short")} ${deskDay(day, true)}` }))} />
          </div>
        ) : null}
        {state === "loading" ? (
          <p className="nx-quiet" role="status">{t("ops.reading_short")}</p>
        ) : state === "error" ? (
          <ErrLine text={t("ops.error.sheet")} t={t} onRetry={timeline.refresh} />
        ) : sheet ? (
          <SheetBody sheet={sheet} t={t} nowMs={nowMs} words={words} canRecord={canRecord && !glance && state !== "stale"} limit={SHEET_LINES_SHOWN[layout]} onOpenSheet={() => setDrawer({ kind: "sheet" })} onRecorded={timeline.refresh} />
        ) : (
          <p className="nx-quiet">{t("ops.sheet.nothing")}</p>
        )}
      </div>
      <footer className="nx-pf"><span>{t("ops.sheet.foot")}</span></footer>
    </section>
  );

  const capacityPanel = (
    <section className="nx-pnl ops-capacity" aria-labelledby="ops-capacity-title" data-ops-panel="capacity">
      <header className="nx-ph">
        <h2 id="ops-capacity-title">{capacityDay ? t("ops.capacity.title", { day: deskDay(capacityDay, true) }) : t("ops.capacity.title_none")}</h2>
        <span className="nx-meta">{t("ops.capacity.meta")}</span>
      </header>
      <div className="nx-pb" tabIndex={0} role="region" aria-labelledby="ops-capacity-title">
        {bookings.loading && !bookings.data ? (
          <p className="nx-quiet" role="status">{t("ops.reading_short")}</p>
        ) : bookings.error && !bookings.data ? (
          <ErrLine text={t("ops.error.capacity")} t={t} onRetry={bookings.refresh} />
        ) : state === "loading" ? (
          <p className="nx-quiet" role="status">{t("ops.reading_short")}</p>
        ) : (
          <CapacityList lines={capacity} held={bookings.data?.rows.length ?? 0} t={t} />
        )}
        <p className="ops-gap" data-ops-gap="capacity-stages">{t("ops.capacity.not_recorded")}</p>
      </div>
    </section>
  );

  const stillToSell = (
    <section className="nx-pnl ops-balance" aria-labelledby="ops-balance-title" data-ops-panel="balance">
      <header className="nx-ph">
        <h2 id="ops-balance-title">{t("ops.balance.title")}</h2>
        <span className="nx-meta">{t("ops.balance.meta")}</span>
      </header>
      <div className="nx-pb">
        {state === "loading" ? (
          <p className="nx-quiet" role="status">{t("ops.reading_short")}</p>
        ) : state === "error" ? (
          <ErrLine text={t("ops.error.timeline")} t={t} onRetry={timeline.refresh} />
        ) : state === "empty" ? (
          <p className="nx-quiet">{t("ops.empty.title")}</p>
        ) : data ? (
          <SimulatedScope scope={scope} notice={t("ops.all_simulated")}>
            <BalanceGlance data={data} days={visibleDays(data, 1, layout === "phone" ? 2 : 3)} t={t} dim={state === "stale"} />
          </SimulatedScope>
        ) : null}
      </div>
    </section>
  );

  const readOnly = !canRecord ? <p className="nx-read-only ops-read-only" data-ops-read-only="">{t("ops.read_only")}</p> : null;

  return (
    <div ref={fitRef} className="ops-screen" data-ops-screen="" data-layout={layout} data-state={state} data-density={compact ? "compact" : undefined} data-drawer={drawer ? drawer.kind : undefined}>
      {glance ? <p className="nx-read-only ops-read-only" data-ops-read-only="glance">{t("ops.glance_note")}</p> : readOnly}
      {notice}
      {toolbar}
      {layout === "phone" ? (
        <>
          {stillToSell}
          {deadlinesPanel}
        </>
      ) : layout === "tablet" ? (
        <>
          {stillToSell}
          {deadlinesPanel}
          {sheetPanel}
        </>
      ) : (
        <>
          <div className="ops-main">
            {flowsPanel}
            {capacityPanel}
          </div>
          <div className="ops-side">
            {deadlinesPanel}
            {sheetPanel}
          </div>
        </>
      )}
      <Drawer
        open={drawer?.kind === "line"}
        title={drawer && drawer.kind === "line" ? drawer.row.label : ""}
        meta={drawer && drawer.kind === "line" ? lineMeta(drawer.hub, drawer.row, t) : undefined}
        size="md"
        onClose={() => setDrawer(null)}
        testId="ops-drawer-line"
        actions={drawer && drawer.kind === "line" && drawer.row.group === "storage" ? <Button size="sm" variant="quiet" onClick={() => onOpen({ kind: "storage" })}>{t("ops.drawer.open_storage")}</Button> : null}
        footer={<span>{t("ops.drawer.foot")}</span>}
      >
        {drawer && drawer.kind === "line" && data ? <LineDetail data={data} hub={drawer.hub} row={drawer.row} nowMs={nowMs} t={t} words={words} /> : null}
      </Drawer>
      <Drawer
        open={drawer?.kind === "cargo"}
        title={drawer && drawer.kind === "cargo" ? t("ops.cargo.title", { terminal: drawer.row.label }) : ""}
        meta={drawer && drawer.kind === "cargo" ? lineMeta(drawer.hub, drawer.row, t) : undefined}
        size="md"
        onClose={() => setDrawer(null)}
        testId="ops-drawer-cargo"
        actions={<Button size="sm" variant="quiet" onClick={() => onOpen({ kind: "book" })}>{t("ops.cargo.open_book")}</Button>}
        footer={<span>{t("ops.cargo.foot")}</span>}
      >
        {drawer && drawer.kind === "cargo" && drawer.row.cargo_id && data ? <CargoDetail data={data} hub={drawer.hub} row={drawer.row} cargoId={drawer.row.cargo_id} quotes={quotes} nowMs={nowMs} t={t} words={words} /> : null}
      </Drawer>
      <Drawer
        open={drawer?.kind === "sheet"}
        title={chosenSheetDay ? t("ops.sheet.title", { day: deskDay(chosenSheetDay) }) : ""}
        meta={t("ops.sheet.meta")}
        size="md"
        onClose={() => setDrawer(null)}
        testId="ops-drawer-sheet"
        footer={<span>{t("ops.sheet.foot")}</span>}
      >
        {drawer?.kind === "sheet" && sheet ? <SheetDocument sheet={sheet} t={t} nowMs={nowMs} words={words} /> : null}
      </Drawer>
    </div>
  );
}

/* ------------------------------------------------------------------ pieces */

function ErrLine({ text, t, onRetry }: { text: string; t: Translate; onRetry: () => void }) {
  return (
    <p className="nx-errline" role="alert">
      <span>{text}</span>
      <Button size="sm" variant="quiet" onClick={onRetry}>{t("opp.retry")}</Button>
    </p>
  );
}

function SimTag({ t }: { t: Translate }) {
  return (
    <span className="ds-cell-mark" data-state="simulated" title={t("ops.sim_long")}>
      <span aria-hidden="true">{t("board.sim")}</span>
      <span className="ds-visually-hidden">{t("ops.sim_long")}</span>
    </span>
  );
}

function hubUnitWord(hub: OperationsHubDTO): string {
  return `${hub.hub} · ${hub.unit}`;
}

function lineMeta(hub: OperationsHubDTO, row: OperationsRowDTO, t: Translate): string {
  return [hubUnitWord(hub), row.point, row.book ? t("ops.whose", { book: row.book }) : null].filter(Boolean).join(" · ");
}

function NextText({ line, nowMs, t, words }: { line: DeadlineLine; nowMs: number; t: Translate; words: CountdownWords }) {
  const figure = countdown(line.atMs, nowMs, line.timeZone, words);
  return (
    <span className={`ops-next-text nx-cd-${figure?.tone ?? "neutral"}`}>
      {t(`ops.deadline.${line.kind}`, { hub: line.hub, day: deskDay(line.gasDay), count: line.count })}
      {figure ? ` · ${t("ops.deadline.by", { at: figure.at })}` : ""}
      {figure?.left ? ` · ${words.inTime(figure.left)}` : ""}
    </span>
  );
}

function DeadlineList({ lines, nowMs, t, words, limit, dim }: { lines: DeadlineLine[]; nowMs: number; t: Translate; words: CountdownWords; limit: number; dim: boolean }) {
  const coming = lines.filter((line) => !line.passed);
  const passed = lines.filter((line) => line.passed);
  const shownComing = coming.slice(0, limit);
  const shownPassed = passed.slice(0, Math.max(0, limit - shownComing.length));
  const more = coming.length - shownComing.length + passed.length - shownPassed.length;
  const item = (line: DeadlineLine) => {
    const figure = countdown(line.atMs, nowMs, line.timeZone, words);
    return (
      <li key={line.key} data-deadline-kind={line.kind} data-passed={line.passed ? "true" : undefined}>
        <span className="ops-dl-what">
          <span>{t(`ops.deadline.${line.kind}`, { hub: line.hub, day: deskDay(line.gasDay), count: line.count })}</span>
          {line.labels.length ? <span className="nx-meta" title={line.labels.join(", ")}>{line.labels.slice(0, 2).join(", ")}{line.labels.length > 2 ? ` ${t("ops.more", { count: line.labels.length - 2 })}` : ""}</span> : null}
        </span>
        <span className={`ops-dl-at nx-cd-${line.passed ? "neutral" : figure?.tone ?? "neutral"}`}>
          {/* A passed deadline names its zone too ("passed Thu 13:00 UK"), never a bare clock. */}
          <span>{line.passed ? (figure ? words.passed(figure.at) : "") : t("ops.deadline.by", { at: figure?.at ?? "" })}</span>
          {figure?.left ? <span className="nx-meta">{figure.left}</span> : null}
        </span>
      </li>
    );
  };
  return (
    <div className={dim ? "ops-dim" : undefined}>
      <ul className="ops-dl" data-ops-deadlines="">{shownComing.map(item)}</ul>
      {shownPassed.length ? (
        <>
          <p className="ops-group-head">{t("opp.group.passed")}</p>
          <ul className="ops-dl" data-ops-deadlines="passed">{shownPassed.map(item)}</ul>
        </>
      ) : null}
      {more > 0 ? <p className="nx-meta ops-more" data-more={more}>{t("ops.more", { count: more })}</p> : null}
    </div>
  );
}

/** The table's rows for the filter, the hub's group head and its balance rows. */
function FlowsTable({ data, days, filter, capacity, capacityDay, t, compact, onRow }: {
  data: OperationsTimelineDTO;
  days: OperationsTimelineDTO["days"];
  filter: SourceFilter;
  capacity: readonly CapacityLine[];
  capacityDay: string | null;
  t: Translate;
  compact: boolean;
  onRow: (hub: OperationsHubDTO, row: OperationsRowDTO) => void;
}) {
  const pills = useSimulatedPills();
  const dayIds = days.map((day) => day.gas_day);
  const trackedIds = new Set(data.days.filter((day) => day.tracked).map((day) => day.gas_day));
  const dayHead = (day: OperationsTimelineDTO["days"][number]) => (day.which === "today" ? t("ops.day.within") : day.which === "tomorrow" ? t("ops.day.ahead") : isWeekend(day.gas_day) ? t("ops.day.weekend") : "");
  return (
    <table className="ops-table" data-ops-table="" data-density={compact ? "compact" : undefined}>
      <colgroup>
        <col className="ops-col-flow" />
        <col className="ops-col-cap" />
        {days.map((day) => <col key={day.gas_day} className={day.which === "tomorrow" ? "ops-col-da" : undefined} />)}
      </colgroup>
      <thead>
        <tr>
          <th scope="col">{t("ops.col.flow")}</th>
          <th scope="col" className="ops-num">{capacityDay ? t("ops.col.capacity", { day: deskDay(capacityDay) }) : t("ops.col.capacity_none")}</th>
          {days.map((day) => (
            <th key={day.gas_day} scope="col" className="ops-num" data-which={day.which}>
              <span>{deskDay(day.gas_day, true)}</span>
              <span className="ops-th-sub">{dayHead(day)}</span>
            </th>
          ))}
        </tr>
      </thead>
      {data.hubs.map((hub) => {
        const rows = filterRows(hub.rows, filter);
        if (!rows.length && filter !== "all") return null;
        const provisional = provisionalDays(hub, dayIds);
        const delegated = hub.days.find((day) => day.gas_day === dayIds[0])?.delegated ?? [];
        return (
          <tbody key={hub.hub} data-ops-hub={hub.hub}>
            <tr className="ops-hub-head">
              <th scope="rowgroup" colSpan={2 + days.length}>{hubUnitWord(hub)}</th>
            </tr>
            {rows.map((row) => {
              const capLine = rowCapacity(capacity, row);
              return (
                <tr key={row.key} className="ops-row" data-ops-row={row.group} data-cargo={row.cargo_id ?? undefined}>
                  <th scope="row">
                    <button type="button" className="ops-row-button" onClick={() => onRow(hub, row)} title={t("ops.row.open")}>
                      <span className="ops-row-label">{rowTitle(row, t)}</span>
                      <span className="ops-row-sub">{[row.label !== rowTitle(row, t) && row.group !== "trades" ? row.label : null, row.book ? t("ops.whose", { book: row.book }) : null].filter(Boolean).join(" · ")}</span>
                    </button>
                  </th>
                  <td className="ops-num ops-cap">{capLine ? <CapacityCell line={capLine} t={t} /> : <span className="nx-quiet" title={t("ops.capacity.none_title")}>–</span>}</td>
                  {days.map((day) => {
                    const cell = row.days[day.gas_day];
                    if (!cell) return <td key={day.gas_day} className="ops-num ops-cell" data-which={day.which}><span className="nx-quiet">–</span></td>;
                    const word = cellWord(cell, trackedIds.has(day.gas_day));
                    const status = cell.status;
                    return (
                      <td key={day.gas_day} className="ops-num ops-cell" data-which={day.which} data-word={word} title={statusTitle(cell, t)}>
                        <span className="ops-qty">
                          {quantityText(cell.quantity.value, hub.unit)}
                          {cell.simulated && pills ? <SimTag t={t} /> : null}
                        </span>
                        <span className={`ops-word ops-tone-${wordTone(word)}`}>{t(`ops.word.${word}`)}{status?.mismatch?.over_tolerance ? ` · ${t("ops.word.mismatch")}` : ""}</span>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
            {delegated.length ? (
              <tr className="ops-delegated">
                <td colSpan={2 + days.length}>{delegated.map((item) => t("ops.delegated", { label: item.label, quantity: quantityText(item.quantity.value, hub.unit, false), unit: hub.unit, trader: item.trader_name || item.trader, day: deskDay(dayIds[0]) })).join(" · ")}</td>
              </tr>
            ) : null}
            <tr className="ops-balance-row" data-ops-balance={hub.hub}>
              <th scope="row">{t("ops.balance.row")}</th>
              <td />
              {days.map((day) => {
                const summary = hub.days.find((item) => item.gas_day === day.gas_day);
                if (!summary) return <td key={day.gas_day} className="ops-num" data-which={day.which}><span className="nx-quiet">–</span></td>;
                const word = balanceWord(summary, provisional.has(day.gas_day));
                return (
                  <td key={day.gas_day} className="ops-num" data-which={day.which} data-balance={word} title={t(`ops.balance.title_${word}`, { band: quantityText(summary.band ? (hub.unit === "th/d" ? summary.band.mwh * 1000 / 29.3071 : summary.band.mwh) : 0, hub.unit, false), unit: hub.unit })}>
                    <span className="ops-qty"><strong>{quantityText(summary.net.value, hub.unit)}</strong>{summary.simulated && pills ? <SimTag t={t} /> : null}</span>
                    <span className={`ops-word ops-tone-${word === "in_band" ? "neutral" : word === "provisional" ? "neutral" : "attn"}`}>{t(`ops.balance.${word}`)}</span>
                  </td>
                );
              })}
            </tr>
            <tr className="ops-cost-row">
              <th scope="row">{t("ops.balance.cost_row", { currency: hub.currency })}</th>
              <td />
              {days.map((day) => {
                const summary = hub.days.find((item) => item.gas_day === day.gas_day);
                const cost = summary?.cost_of_nothing;
                const provisionalDay = provisional.has(day.gas_day);
                if (!cost || provisionalDay) return <td key={day.gas_day} className="ops-num" data-which={day.which}><span className="nx-quiet" title={provisionalDay ? t("ops.balance.title_provisional") : undefined}>–</span></td>;
                if (cost.basis === "balanced") return <td key={day.gas_day} className="ops-num" data-which={day.which}><span className="nx-quiet">0</span></td>;
                if (cost.value === null) return <td key={day.gas_day} className="ops-num" data-which={day.which}><NoSource title={cost.reason ?? t("ops.cost.missing")} /></td>;
                return (
                  <td key={day.gas_day} className="ops-num" data-which={day.which} title={costTitle(cost, t)}>
                    <span className="ops-qty">{moneyText(cost.value, cost.currency)}</span>
                    <span className="ops-word ops-tone-neutral">{t(`ops.cost.${cost.basis}`)}</span>
                  </td>
                );
              })}
            </tr>
          </tbody>
        );
      })}
    </table>
  );
}

function isWeekend(day: string): boolean {
  const date = new Date(`${day}T12:00:00Z`);
  return date.getUTCDay() === 0 || date.getUTCDay() === 6;
}

function rowTitle(row: OperationsRowDTO, t: Translate): string {
  switch (row.group) {
    case "entry":
      return row.point ? t("ops.row.entry", { point: row.point }) : row.label;
    case "send_out":
      // A cargo's plan and a slot's assumed rate at one terminal are two lines: say which.
      return t(row.cargo_id ? "ops.row.cargo_send_out" : "ops.row.slot_send_out", { terminal: row.label });
    case "storage":
      return t(row.direction === "in" ? "ops.row.withdrawal" : "ops.row.injection", { label: row.label });
    case "trades":
      return t("ops.row.trade", { label: row.label });
    default:
      return row.label;
  }
}

function statusTitle(cell: OperationsRowDTO["days"][string], t: Translate): string {
  const parts = [t(`ops.basis.${cell.basis}`, { defaultValue: cell.basis })];
  const status = cell.status;
  if (status) {
    if (status.origin === "import") parts.push(t("ops.status.by_agent"));
    else if (status.origin === "manual" && status.by) parts.push(t("ops.status.by_hand", { by: status.by }));
    if (status.mismatch) parts.push(t("ops.status.mismatch", { pct: status.mismatch.pct, tolerance: status.mismatch.tolerance_pct }));
  }
  for (const adjustment of cell.adjustments) parts.push(t("ops.status.outage", { asset: adjustment.asset, share: adjustment.share_out_pct }));
  return parts.join(" · ");
}

function costTitle(cost: NonNullable<OperationsHubDTO["days"][number]["cost_of_nothing"]>, t: Translate): string {
  if (cost.basis === "published") return t("ops.cost.title_published", { day: deskDay(cost.published_gas_day ?? ""), publisher: cost.published_publisher ?? cost.published_source ?? "", rate: cost.rate, unit: cost.rate_unit });
  if (cost.basis === "assumption") return t("ops.cost.title_assumption", { set: cost.assumption_set ?? "", rate: cost.rate, unit: cost.rate_unit });
  return cost.reason ?? "";
}

function CapacityCell({ line, t }: { line: CapacityLine; t: Translate }) {
  if (line.heldMwh === null) return <span title={t("ops.capacity.unit_title", { unit: line.booking.quantity_unit })}>{t("ops.capacity.held_only", { quantity: quantityText(line.booking.quantity, line.booking.quantity_unit, false), unit: line.booking.quantity_unit })}</span>;
  const short = (line.shortMwh ?? 0) > 0.5;
  return (
    <span className={short ? "ops-tone-attn" : undefined} title={t("ops.capacity.cell_title", { facility: line.booking.facility_name ?? line.booking.facility_id })}>
      {t("ops.capacity.held_needed", { held: quantityText(line.heldMwh, "MWh/d", false), needed: quantityText(line.neededMwh, "MWh/d", false) })}
    </span>
  );
}

function CapacityList({ lines, held, t }: { lines: readonly CapacityLine[]; held: number; t: Translate }) {
  if (!lines.length) return <p className="nx-quiet">{held ? t("ops.capacity.none_matching", { count: held }) : t("ops.capacity.none_held")}</p>;
  return (
    <table className="ops-cap-table" data-ops-capacity="">
      <thead>
        <tr>
          <th scope="col">{t("ops.capacity.col.facility")}</th>
          <th scope="col">{t("ops.capacity.col.kind")}</th>
          <th scope="col" className="ops-num">{t("ops.capacity.col.held")}</th>
          <th scope="col" className="ops-num">{t("ops.capacity.col.needed")}</th>
          <th scope="col" className="ops-num">{t("ops.capacity.col.short")}</th>
        </tr>
      </thead>
      <tbody>
        {lines.map((line) => (
          <tr key={`${line.booking.booking_id}:${line.hub}`}>
            <th scope="row">
              <span>{line.booking.facility_name ?? line.booking.facility_id}</span>
              <span className="nx-meta"> · {line.hub} · {[...new Set(line.rows.map((row) => row.label))].join(", ")}</span>
            </th>
            <td>{t(`ops.capacity.kind.${line.booking.kind}`, { defaultValue: line.booking.kind })}{line.booking.product ? ` · ${t(`ops.capacity.product.${line.booking.product}`, { defaultValue: line.booking.product })}` : ""}</td>
            <td className="ops-num">{line.heldMwh === null ? `${quantityText(line.booking.quantity, line.booking.quantity_unit, false)} ${line.booking.quantity_unit}` : `${quantityText(line.heldMwh, "MWh/d", false)} MWh/d`}</td>
            <td className="ops-num">{quantityText(line.neededMwh, "MWh/d", false)} MWh/d</td>
            <td className="ops-num">{line.shortMwh === null ? "–" : line.shortMwh > 0.5 ? <span className="ops-tone-attn">{quantityText(line.shortMwh, "MWh/d", false)} MWh/d</span> : t("ops.capacity.covered")}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function SheetBody({ sheet, t, nowMs, words, canRecord, limit, onOpenSheet, onRecorded }: {
  sheet: InstructionSheet;
  t: Translate;
  nowMs: number;
  words: CountdownWords;
  canRecord: boolean;
  limit: number;
  onOpenSheet: () => void;
  onRecorded: () => void;
}) {
  const [busy, setBusy] = useState<null | "sent" | "confirmed">(null);
  const [failed, setFailed] = useState<string | null>(null);
  const toSend = linesToRecord(sheet, "sent");
  const toConfirm = linesToRecord(sheet, "confirmed");
  const record = async (target: "sent" | "confirmed") => {
    const lines = target === "sent" ? toSend : toConfirm;
    setBusy(target);
    setFailed(null);
    try {
      for (const line of lines) {
        await api.recordGasDayStatus({ gas_day: sheet.gasDay, line_ref: line.ref, step: recordStep(line), status: target, quantity_mwh: Math.abs(line.quantity.mwh) });
      }
      showToast(t(target === "sent" ? "ops.sheet.recorded_sent" : "ops.sheet.recorded_confirmed", { count: lines.length, day: deskDay(sheet.gasDay) }));
      onRecorded();
    } catch (error) {
      setFailed(t("ops.sheet.record_failed", { reason: error instanceof Error ? error.message : String(error) }));
      onRecorded();
    } finally {
      setBusy(null);
    }
  };
  if (sheet.stage === "empty") return <p className="nx-quiet">{t("ops.sheet.nothing")}</p>;
  // Lines needing the trader first (to instruct, a mismatch), then the rest; the list ends on a
  // whole line with "N more" (the full sheet opens in the drawer).
  const ordered = [...sheet.lines].sort((a, b) => sheetRank(a) - sheetRank(b));
  const shown = ordered.slice(0, limit);
  const more = sheet.lines.length - shown.length;
  return (
    <div className="ops-sheet-body">
      <div className="ops-sheet-scroll" tabIndex={0} role="region" aria-label={t("ops.sheet.steps")}>
      <StepSequence
        label={t("ops.sheet.steps")}
        steps={[
          { id: "prepared", title: t("ops.sheet.step.prepared"), detail: t("ops.sheet.step.prepared_detail", { count: sheet.lines.length }), state: "done" },
          { id: "sent", title: t("ops.sheet.step.sent"), detail: sheet.toInstruct ? t("ops.sheet.step.sent_open", { count: sheet.toInstruct }) : t("ops.sheet.step.sent_done"), state: sheet.stage === "prepared" ? "now" : "done" },
          { id: "confirmed", title: t("ops.sheet.step.confirmed"), detail: t("ops.sheet.step.confirmed_detail", { confirmed: sheet.confirmed, count: sheet.lines.length }), state: sheet.stage === "confirmed" ? "done" : sheet.stage === "sent" ? "now" : "locked" },
        ]}
      />
      <ul className="ops-sheet-lines" data-ops-sheet="">
        {shown.map((line) => {
          const word = statusWord(line.status);
          const zone = deskTimeZone(line.hub);
          return (
            <li key={`${line.ref}:${line.step}`} data-status={line.status}>
              <span className="ops-sheet-what">
                <span>{line.label}</span>
                <span className="nx-meta">{[line.hub, line.point].filter(Boolean).join(" · ")}{line.origin === "manual" && line.by && line.atUtc ? ` · ${t("ops.sheet.by", { by: line.by, at: clockText(Date.parse(line.atUtc), nowMs, zone, words) })}` : line.origin === "import" && line.atUtc ? ` · ${t("ops.sheet.by_agent", { at: clockText(Date.parse(line.atUtc), nowMs, zone, words) })}` : ""}</span>
                {line.mismatch?.over_tolerance ? <span className="ops-tone-attn">{t("ops.sheet.mismatch", { quantity: quantityText(line.mismatch.quantity.value, line.unit), unit: line.unit, pct: line.mismatch.pct })}</span> : null}
              </span>
              <span className="ops-num ops-qty">{quantityText(line.quantity.value, line.unit, false)} <span className="nx-meta">{line.unit}</span></span>
              <span className={`ops-word ops-tone-${wordTone(word)}`}>{word ? t(`ops.word.${word}`) : line.status}</span>
            </li>
          );
        })}
      </ul>
      {more > 0 ? <p className="nx-meta ops-more" data-more={more}>{t("ops.more", { count: more })}</p> : null}
      {sheet.trades.length ? <p className="nx-meta">{t("ops.sheet.trades", { hubs: sheet.trades.map((trade) => `${trade.hub} ${quantityText(trade.quantity.value, trade.unit)} ${trade.unit}`).join(" · ") })}</p> : null}
      {sheet.lastManual ? <p className="nx-meta" data-ops-colleague="">{t("ops.sheet.last_manual", { by: sheet.lastManual.by, at: clockText(Date.parse(sheet.lastManual.atUtc), nowMs, MARKET_TIME_ZONE, words) })}</p> : null}
      </div>
      {failed ? <p className="nx-errline" role="alert">{failed}</p> : null}
      <p className="ops-sheet-actions">
        <Button size="sm" variant="secondary" onClick={onOpenSheet}>{t("ops.sheet.open")}</Button>
        {canRecord ? (
          <>
            <Button size="sm" variant="primary" disabled={!toSend.length || busy !== null} loading={busy === "sent"} onClick={() => void record("sent")} title={toSend.length ? t("ops.sheet.record_sent_title", { count: toSend.length }) : t("ops.sheet.all_sent")}>{t("ops.sheet.record_sent")}</Button>
            <Button size="sm" variant="secondary" disabled={!toConfirm.length || busy !== null} loading={busy === "confirmed"} onClick={() => void record("confirmed")} title={toConfirm.length ? t("ops.sheet.record_confirmed_title", { count: toConfirm.length }) : t("ops.sheet.none_to_confirm")}>{t("ops.sheet.record_confirmed")}</Button>
          </>
        ) : null}
      </p>
    </div>
  );
}

function sheetRank(line: InstructionSheet["lines"][number]): number {
  if (line.mismatch?.over_tolerance) return 0;
  if (line.status === "to_send") return 1;
  if (line.status === "sent") return 2;
  return 3;
}

function sheetWords(sheet: InstructionSheet, t: Translate) {
  return {
    title: t("ops.sheet.doc_title", { day: deskDay(sheet.gasDay, true) }),
    hub: t("ops.sheet.col.hub"),
    point: t("ops.sheet.col.point"),
    flow: t("ops.sheet.col.flow"),
    quantity: t("ops.sheet.col.quantity"),
    unit: t("ops.sheet.col.unit"),
    status: t("ops.sheet.col.status"),
    trades: t("ops.sheet.trade_status"),
    statusWord: (status: string) => {
      const word = statusWord(status);
      return word ? t(`ops.word.${word}`) : status;
    },
    tradeLabel: (count: number) => t("ops.sheet.trade_label", { count }),
  };
}

function SheetDocument({ sheet, t, nowMs, words }: { sheet: InstructionSheet; t: Translate; nowMs: number; words: CountdownWords }) {
  const text = sheetTable(sheet, sheetWords(sheet, t));
  const rows = text.split("\n").map((line) => line.split("\t"));
  const download = () => {
    const blob = new Blob([text], { type: "text/tab-separated-values;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `instruction-sheet-${sheet.gasDay}.tsv`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const copy = () => {
    void navigator.clipboard?.writeText(text).then(() => showToast(t("ops.sheet.copied")));
  };
  return (
    <div className="ops-sheet-doc" data-ops-sheet-doc="">
      <p className="nx-meta">{t("ops.sheet.prepared_at", { time: zonedClock(nowMs, MARKET_TIME_ZONE, words), uk: zonedClock(nowMs, UK_TIME_ZONE, words) })}</p>
      {/* What is copied, shown as a table: the same rows and cells as the tab-separated text. */}
      <div className="ops-sheet-pre" tabIndex={0} role="region" aria-label={rows[0]?.[0] ?? ""}>
        <table className="ops-sheet-table">
          <caption>{rows[0]?.[0]}</caption>
          <thead>
            <tr>{(rows[1] ?? []).map((cell, index) => <th key={index} scope="col" className={index === 3 ? "ops-num" : undefined}>{cell}</th>)}</tr>
          </thead>
          <tbody>
            {rows.slice(2).map((row, rowIndex) => (
              <tr key={rowIndex}>{row.map((cell, index) => <td key={index} className={index === 3 ? "ops-num" : undefined}>{cell}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="ops-sheet-actions">
        <Button size="sm" variant="secondary" onClick={copy}>{t("ops.sheet.copy")}</Button>
        <Button size="sm" variant="secondary" onClick={download}>{t("ops.sheet.download")}</Button>
      </p>
      <p className="nx-meta">{t("ops.sheet.never_sends")}</p>
    </div>
  );
}

function LineDetail({ data, hub, row, nowMs, t, words }: { data: OperationsTimelineDTO; hub: OperationsHubDTO; row: OperationsRowDTO; nowMs: number; t: Translate; words: CountdownWords }) {
  const zone = deskTimeZone(hub.hub);
  const tracked = new Set(data.days.filter((day) => day.tracked).map((day) => day.gas_day));
  return (
    <table className="ops-detail-table" data-ops-line-detail="">
      <thead>
        <tr>
          <th scope="col">{t("ops.detail.day")}</th>
          <th scope="col" className="ops-num">{t("ops.detail.quantity", { unit: hub.unit })}</th>
          <th scope="col">{t("ops.detail.status")}</th>
          <th scope="col">{t("ops.detail.next")}</th>
        </tr>
      </thead>
      <tbody>
        {data.days.filter((day) => row.days[day.gas_day]).map((day) => {
          const cell = row.days[day.gas_day];
          const word = cellWord(cell, tracked.has(day.gas_day));
          const status = cell.status;
          const deadline = status?.deadline ? countdown(status.deadline.at_utc, nowMs, zone, words) : null;
          return (
            <tr key={day.gas_day}>
              <th scope="row">{deskDay(day.gas_day, true)}</th>
              <td className="ops-num">{quantityText(cell.quantity.value, hub.unit)}</td>
              <td>
                <span className={`ops-tone-${wordTone(word)}`}>{t(`ops.word.${word}`)}</span>
                {status?.origin === "manual" && status.by && status.at_utc ? <span className="nx-meta"> · {t("ops.sheet.by", { by: status.by, at: clockText(Date.parse(status.at_utc), nowMs, zone, words) })}</span> : null}
                {status?.origin === "import" && status.at_utc ? <span className="nx-meta"> · {t("ops.sheet.by_agent", { at: clockText(Date.parse(status.at_utc), nowMs, zone, words) })}</span> : null}
                <span className="nx-meta"> · {t(`ops.basis.${cell.basis}`, { defaultValue: cell.basis })}</span>
              </td>
              <td>{deadline ? (deadline.past ? deadline.headline : `${t("ops.deadline.by", { at: deadline.at })} · ${deadline.left}`) : "–"}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/** A quote whose delivery window holds the gas day's start at the hub (05:00 UTC in winter). */
function priceForDay(quotes: readonly MarketQuoteDTO[], hub: string, gasDay: string): MarketQuoteDTO | null {
  const start = Date.parse(`${gasDay}T05:00:00Z`);
  const candidates = quotes.filter((quote) => quote.hub.toUpperCase() === hub.toUpperCase() && Date.parse(quote.delivery_start_utc) <= start && Date.parse(quote.delivery_end_utc) > start);
  // The shortest window is the day's own product (DA before WE before BOM before the month).
  return candidates.sort((a, b) => (Date.parse(a.delivery_end_utc) - Date.parse(a.delivery_start_utc)) - (Date.parse(b.delivery_end_utc) - Date.parse(b.delivery_start_utc)))[0] ?? null;
}

function quotePrice(quote: MarketQuoteDTO): number | null {
  if (quote.last_price !== null && quote.last_price !== undefined) return quote.last_price;
  if (quote.bid_price !== null && quote.bid_price !== undefined && quote.ask_price !== null && quote.ask_price !== undefined) return (quote.bid_price + quote.ask_price) / 2;
  return null;
}

function CargoDetail({ data, hub, row, cargoId, quotes, nowMs, t, words }: { data: OperationsTimelineDTO; hub: OperationsHubDTO; row: OperationsRowDTO; cargoId: string; quotes: readonly MarketQuoteDTO[]; nowMs: number; t: Translate; words: CountdownWords }) {
  const plan = useCachedRead<CargoPlanDTO>(readKey(`/lng/cargoes/${cargoId}/plan`), (signal) => api.cargoPlan(cargoId, undefined, { signal }).then((r) => r.data));
  const pills = useSimulatedPills();
  const tracked = new Set(data.days.filter((day) => day.tracked).map((day) => day.gas_day));
  const sendOut = Object.values(row.days).sort((a, b) => a.gas_day.localeCompare(b.gas_day));
  const contract = plan.data?.contract ?? null;
  const payCurrency = contract ? String((contract as Record<string, unknown>).currency ?? (contract as Record<string, unknown>).payment_currency ?? (contract as Record<string, unknown>).price_currency ?? "") : "";
  const values = sendOut.map((cell) => {
    const quote = priceForDay(quotes, hub.hub, cell.gas_day);
    const price = quote ? quotePrice(quote) : null;
    // Value in the hub's currency per MWh: NBP is quoted in pence per therm, not valued here.
    const value = price !== null && quote && /\/MWh$/i.test(quote.unit) ? price * Math.abs(cell.quantity.mwh) : null;
    return { cell, quote, price, value };
  });
  const valueCurrency = values.find((item) => item.quote)?.quote?.currency ?? hub.currency;
  const anyValue = values.some((item) => item.value !== null);
  return (
    <div className="ops-cargo" data-ops-cargo={cargoId}>
      {plan.loading && !plan.data ? <p className="nx-quiet" role="status">{t("ops.reading_short")}</p> : null}
      {plan.error && !plan.data ? <ErrLine text={t("ops.error.cargo")} t={t} onRetry={plan.refresh} /> : null}
      {plan.data ? (
        <p className="nx-meta">
          {[plan.data.cargo.vessel_name, plan.data.cargo.destination_terminal, plan.data.plan.berth_utc ? t("ops.cargo.berth", { at: clockText(Date.parse(plan.data.plan.berth_utc), nowMs, MARKET_TIME_ZONE, words) }) : null, t(`ops.cargo.slot.${plan.data.plan.slot_status}`, { defaultValue: plan.data.plan.slot_status })].filter(Boolean).join(" · ")}
        </p>
      ) : null}
      <h3 className="ops-h3">{t("ops.cargo.by_day")}</h3>
      <table className="ops-detail-table" data-ops-cargo-days="">
        <thead>
          <tr>
            <th scope="col">{t("ops.detail.day")}</th>
            <th scope="col" className="ops-num">{t("ops.cargo.send_out", { unit: hub.unit })}</th>
            <th scope="col">{t("ops.detail.status")}</th>
            <th scope="col" className="ops-num">{t("ops.cargo.value", { currency: valueCurrency })}</th>
          </tr>
        </thead>
        <tbody>
          {values.map(({ cell, quote, price, value }) => {
            const word = cellWord(cell, tracked.has(cell.gas_day));
            return (
              <tr key={cell.gas_day}>
                <th scope="row">{deskDay(cell.gas_day, true)}</th>
                <td className="ops-num">{quantityText(cell.quantity.value, hub.unit, false)}{cell.simulated && pills ? <SimTag t={t} /> : null}</td>
                <td><span className={`ops-tone-${wordTone(word)}`}>{t(`ops.word.${word}`)}</span></td>
                <td className="ops-num" title={quote ? t("ops.cargo.value_title", { product: quote.product, price: formatMeasure("price", price, { bare: true }), unit: quote.unit }) : undefined}>
                  {value === null ? <NoSource /> : (
                    <>
                      {moneyText(value, quote?.currency ?? hub.currency)}
                      {quote?.simulated ? <SimTag t={t} /> : null}
                    </>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <h3 className="ops-h3">{t("ops.cargo.fx_title")}</h3>
      <p data-ops-fx="">
        {!plan.data
          ? t("ops.reading_short")
          : !payCurrency
            ? t("ops.cargo.fx_unknown")
            : payCurrency.toUpperCase() === valueCurrency.toUpperCase()
              ? t("ops.cargo.fx_none", { currency: payCurrency })
              : anyValue
                ? t("ops.cargo.fx_exposure", { pay: payCurrency, currency: valueCurrency })
                : t("ops.cargo.fx_exposure_no_value", { pay: payCurrency, currency: valueCurrency })}
      </p>
      <p className="nx-meta">{t("ops.cargo.fx_reminder")}</p>
      {plan.data?.plan.months.length ? (
        <>
          <h3 className="ops-h3">{t("ops.cargo.exposure")}</h3>
          <table className="ops-detail-table">
            <thead>
              <tr>
                <th scope="col">{t("ops.cargo.month")}</th>
                <th scope="col" className="ops-num">{t("ops.cargo.physical")}</th>
                <th scope="col" className="ops-num">{t("ops.cargo.hedged")}</th>
                <th scope="col" className="ops-num">{t("ops.cargo.open")}</th>
              </tr>
            </thead>
            <tbody>
              {plan.data.plan.months.map((month) => (
                <tr key={`${month.hub}:${month.month}`}>
                  <th scope="row">{month.hub} {formatMonth(month.month)}</th>
                  <td className="ops-num">{quantityText(month.physical_mwh, "MWh", false)}</td>
                  <td className="ops-num">{quantityText(month.hedge_mwh, "MWh", false)}</td>
                  <td className="ops-num">{quantityText(month.net_mwh, "MWh", false)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="nx-meta">{t("ops.cargo.exposure_note")}</p>
        </>
      ) : null}
    </div>
  );
}

function formatMonth(month: string): string {
  const match = /^(\d{4})-(\d{2})$/.exec(month);
  if (!match) return month;
  const names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${names[Number(match[2]) - 1]}-${match[1].slice(2)}`;
}

/** The glance (tablet, phone): each hub's net per day, with what is still to sell or buy. */
function BalanceGlance({ data, days, t, dim }: { data: OperationsTimelineDTO; days: OperationsTimelineDTO["days"]; t: Translate; dim: boolean }) {
  const pills = useSimulatedPills();
  return (
    <table className={`ops-glance${dim ? " ops-dim" : ""}`} data-ops-glance="">
      <thead>
        <tr>
          <th scope="col">{t("ops.glance.hub")}</th>
          {days.map((day) => <th key={day.gas_day} scope="col" className="ops-num">{deskDay(day.gas_day, true)}</th>)}
        </tr>
      </thead>
      <tbody>
        {data.hubs.map((hub) => {
          const provisional = provisionalDays(hub, days.map((day) => day.gas_day));
          return (
            <tr key={hub.hub}>
              <th scope="row">{hub.hub} <span className="nx-meta">{hub.unit}</span></th>
              {days.map((day) => {
                const summary = hub.days.find((item) => item.gas_day === day.gas_day);
                if (!summary) return <td key={day.gas_day} className="ops-num">–</td>;
                const word = balanceWord(summary, provisional.has(day.gas_day));
                return (
                  <td key={day.gas_day} className="ops-num">
                    <span className="ops-qty">{quantityText(summary.net.value, hub.unit)}{summary.simulated && pills ? <SimTag t={t} /> : null}</span>
                    <span className="ops-word">{t(`ops.balance.${word}`)}</span>
                  </td>
                );
              })}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/** Copy for Excel: one row per flow and balance, units in the header, each hub in its own unit. */
function flowsTable(data: OperationsTimelineDTO | undefined, dayIds: readonly string[], filter: SourceFilter, t: Translate) {
  const headers = [t("ops.col.hub"), t("ops.col.unit"), t("ops.col.flow"), ...dayIds.map((day) => deskDay(day, true))];
  const rows: (string | number | null)[][] = [];
  for (const hub of data?.hubs ?? []) {
    for (const row of filterRows(hub.rows, filter)) {
      rows.push([hub.hub, hub.unit, rowTitle(row, t), ...dayIds.map((day) => row.days[day]?.quantity.value ?? null)]);
    }
    rows.push([hub.hub, hub.unit, t("ops.balance.row"), ...dayIds.map((day) => hub.days.find((item) => item.gas_day === day)?.net.value ?? null)]);
  }
  return { headers, rows, preamble: [t("ops.flows.title"), t("ops.flows.meta")] };
}


