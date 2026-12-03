import { useEffect, useMemo, useState } from "react";

import { api, type DailyBalanceDTO } from "@/api/client";
import { formatQuantity } from "@/app/model/riskLimitsModel";
import { dailyBalanceRateText, dailyBalanceReading } from "@/app/model/gasDayModel";
import { quantityText } from "@/app/model/operationsModel";
import { THERMS_PER_MWH } from "@/app/model/traderBoardModel";
import { GAS_HUBS } from "@/app/contractChoices";
import { deskDay } from "@/app/time/timeFormat";
import { PanelHelp } from "@/components/ui/PanelHelp";
import { DataGrid, type DataGridColumn } from "@/components/ui";
import { serverNotes, serverWarningText, warningKey, type ServerNote } from "@/app/warningLabel";
import { useLineageLookup } from "./CommercialWarningList";

type BalanceDay = DailyBalanceDTO["days"][number];

type Translate = (key: string, options?: Record<string, unknown>) => string;

function signed(value: number): string {
  if (Math.abs(value) < 0.5) return "0";
  return `${value > 0 ? "+" : "−"}${formatQuantity(Math.abs(value)).replace(" MWh", "")}`;
}

/**
 * The desk's gas balance per gas day at one hub. Gas is balanced daily: whatever is still
 * long or short at the end of a gas day is cashed out by the TSO at a penal price. For each
 * coming day this shows the physical lines net, what has been bought and sold on the exchange
 * and bilaterally, and the residual still to close, with what leaving it open would cost. One
 * server definition (`application/gas_day`, the lines of Today's "My gas day"); the cash-out
 * rate is the approved assumption the response names, never typed in here (QA-T-07).
 */
/** The panel's first read (the idle warm-up asks for the same one). */
import { DAILY_BALANCE_FIRST } from "@/app/masterData/warmUpDefaults";
export { DAILY_BALANCE_FIRST };

export function DailyBalancePanel({ t }: { t: Translate }) {
  const [hub, setHub] = useState<string>(DAILY_BALANCE_FIRST.hub);
  const [days, setDays] = useState<number>(DAILY_BALANCE_FIRST.days);
  const [balance, setBalance] = useState<DailyBalanceDTO | null>(null);
  const [warnings, setWarnings] = useState<Array<string | ServerNote>>([]);
  const names = useLineageLookup();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    api
      .dailyBalance({ hub, days }, { signal: controller.signal })
      .then((response) => {
        setBalance(response.data);
        setWarnings(serverNotes(response.meta));
      })
      .catch((caught: unknown) => {
        if (!controller.signal.aborted) setError(caught instanceof Error ? caught.message : String(caught));
      });
    return () => controller.abort();
  }, [hub, days]);

  const currency = balance?.currency ?? (hub === "NBP" ? "GBP" : "EUR");
  // Read the days as Operations reads them (review T15): the net in the hub's desk unit, and a
  // day whose schedule is not in is provisional, not "long: sell".
  const reading = useMemo(() => new Map(dailyBalanceReading(balance?.days ?? []).map((item) => [item.gasDay, item])), [balance]);
  const unit = balance?.days.find((day) => day.net)?.net?.unit ?? "MWh";
  const open = balance?.days.filter((day) => day.state !== "balanced" && reading.get(day.gas_day)?.word !== "provisional") ?? [];
  const exposure = open.reduce((sum, day) => sum + (day.cash_out_cost ?? 0), 0);
  // Review round 3, R8: the summary reads the days as Operations does (a provisional day is
  // neither balanced nor open), and the table speaks one unit, the hub's (th/d at NBP).
  const provisional = balance?.days.filter((day) => reading.get(day.gas_day)?.word === "provisional").length ?? 0;
  const native = (mwh: number) => (unit === "th/d" ? mwh * THERMS_PER_MWH : mwh);

  const balanceColumns = useMemo<DataGridColumn<BalanceDay>[]>(
    () => [
      { id: "day", header: t("balance.gas_day"), rowHeader: true, value: (day) => deskDay(day.gas_day, true) },
      { id: "supply", header: `${t("balance.supply")} ${unit}`, type: "number", value: (day) => native(day.supply), format: (value) => (unit === "MWh" ? formatQuantity(value as number) : quantityText(value as number, unit, false)) },
      { id: "exchange", header: `${t("balance.exchange")} ${unit}`, type: "number", value: (day) => native(day.exchange_bought - day.exchange_sold), format: (value) => (unit === "MWh" ? signed(value as number) : quantityText(value as number, unit)) },
      { id: "bilateral", header: `${t("balance.bilateral")} ${unit}`, type: "number", value: (day) => native(day.bilateral_bought - day.bilateral_sold), format: (value) => (unit === "MWh" ? signed(value as number) : quantityText(value as number, unit)) },
      {
        id: "residual",
        header: `${t("balance.residual")} ${unit}`,
        type: "number",
        value: (day) => day.net?.value ?? day.residual_mwh,
        format: (value, day) => (reading.get(day.gas_day)?.word === "provisional" ? <span className="muted">({quantityText(value as number, unit)})</span> : <strong>{day.net ? quantityText(value as number, unit) : signed(value as number)}</strong>),
      },
      {
        id: "state",
        header: t("balance.state"),
        render: (day) => {
          const word = reading.get(day.gas_day)?.word ?? "in_band";
          const amount = quantityText(Math.abs(day.net?.value ?? day.residual_mwh), unit, false);
          const text = word === "to_sell" ? t("ops.balance.long", { quantity: amount }) : word === "to_buy" ? t("ops.balance.short", { quantity: amount }) : word === "provisional" ? t("ops.balance.provisional_word") : t("balance.state_balanced");
          return <span className="limit-badge" data-status={word === "to_sell" || word === "to_buy" ? "watch" : "ok"} data-balance={word}>{text}</span>;
        },
      },
      {
        id: "cashout",
        header: t("balance.cash_out", { currency: currency }),
        type: "number",
        value: (day) => day.cash_out_cost,
        // A provisional day's cost is shown apart, as Operations shows it: not counted.
        format: (value, day) => (value == null ? "–" : reading.get(day.gas_day)?.word === "provisional" ? <span className="muted">({Math.round(value as number).toLocaleString("en-GB")})</span> : Math.round(value as number).toLocaleString("en-GB")),
      },
    ],
    [currency, t, reading, unit],
  );

  return (
    <section className="workspace-panel span-3 daily-balance-panel" aria-labelledby="daily-balance-title">
      <h2 id="daily-balance-title">{t("balance.title")}</h2>
      <PanelHelp text={t("balance.copy")} label={t("panel.how_to_read")} />
      <div className="licence-form">
        <label>
          <span>{t("selldown.hub")}</span>
          <select value={hub} onChange={(event) => setHub(event.target.value)}>
            {GAS_HUBS.map((code) => <option key={code} value={code}>{code}</option>)}
          </select>
        </label>
        <label>
          <span>{t("balance.days")}</span>
          <select value={days} onChange={(event) => setDays(Number(event.target.value))}>
            {[3, 7, 14, 31].map((count) => <option key={count} value={count}>{t("balance.days_n", { count })}</option>)}
          </select>
        </label>
      </div>
      {error && <p role="alert" className="limit-breaches">{error}</p>}
      {balance && (
        <>
          <p className={open.length ? "balance-headline warning-text" : "balance-headline"}>
            <strong>
              {open.length
                ? t("balance.headline_open", { count: open.length, cost: `${currency} ${Math.round(exposure).toLocaleString()}` })
                : provisional
                  ? t("balance.headline_in_band_provisional", { count: provisional })
                  : t("balance.headline_flat")}
            </strong>{" "}
            {open.length && provisional ? <span data-balance-provisional={provisional}>{t("balance.headline_provisional_tail", { count: provisional })} </span> : null}
            <small className="muted">{dailyBalanceRateText(balance, t)}</small>
          </p>
          <DataGrid
            id="daily-balance"
            className="daily-balance"
            label={t("balance.title")}
            columns={balanceColumns}
            rows={balance.days}
            rowKey={(day) => day.gas_day}
            density="compact"
            rowAttributes={(day) => ({ "data-status": day.state === "balanced" || reading.get(day.gas_day)?.word === "provisional" ? undefined : "watch" })}
          />
          {warnings.length > 0 && <ul className="muted">{warnings.map((warning) => <li key={warningKey(warning)} title={warningKey(warning)}><small>{serverWarningText(warning, t, names.resources)}</small></li>)}</ul>}
        </>
      )}
    </section>
  );
}
