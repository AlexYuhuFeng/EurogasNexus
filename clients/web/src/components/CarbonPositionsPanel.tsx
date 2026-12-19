import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "@/api/client";
import type { CarbonDealDTO, CarbonOptionRowDTO, CarbonPositionRowDTO, CarbonPositionsDTO } from "@/api/carbon";
import {
  formatPrice,
  formatTonnes,
  formatValue,
  sideOf,
  totalParts,
  valuationKey,
  valuationTone,
} from "@/app/model/carbonPositionsModel";
import { formatGasDay, formattingLocale } from "@/app/time/timeFormat";
import { DataGrid, Fold, StatusBadge } from "@/components/ui";

type Translate = (key: string, options?: Record<string, unknown>) => string;

/** The deals behind a figure, on demand: who, when, how much, at what. */
function DealList({ deals, t, locale }: { deals: CarbonDealDTO[]; t: Translate; locale: string }) {
  return (
    <ul className="carbon-deals">
      {deals.map((deal) => (
        <li key={`${deal.system}:${deal.trade_id}`}>
          <strong>{deal.trade_id}</strong>{" "}
          {t(`carbon.side_${deal.side}`)} {formatTonnes(deal.quantity_t, locale).replace(/^[+−]/, "")} t{" "}
          {t(`carbon.instrument_${deal.instrument}`)}
          {deal.price !== null && ` @ ${formatPrice(deal.price, deal.price_unit, locale)}`}
          {deal.strike !== null && ` · ${t(`carbon.option_${deal.option_type ?? "call"}`)} ${formatPrice(deal.strike, deal.price_unit, locale)}`}
          {deal.premium !== null && ` · ${t("carbon.premium")} ${formatPrice(deal.premium, deal.price_unit, locale)}`}
          <small className="muted">
            {" "}
            {[deal.trade_date, deal.venue, deal.counterparty].filter(Boolean).join(" · ")} · {deal.system}
          </small>
        </li>
      ))}
    </ul>
  );
}

function positionProvenance(row: CarbonPositionRowDTO, t: Translate, locale: string, day: (value: string) => string) {
  const valuation = row.valuation;
  return (
    <>
      {valuation.state === "missing" ? (
        <p>{t("carbon.valuation_missing")}</p>
      ) : (
        <p data-carbon-basis={valuation.basis}>
          {t(valuationKey(valuation))}
          {valuation.as_of ? ` · ${day(valuation.as_of)}` : ""}
          {valuation.source ? ` · ${t("carbon.source_stated", { source: valuation.source })}` : ""}
          {valuation.contract_priced !== row.contract ? ` · ${t("carbon.priced_at", { contract: valuation.contract_priced })}` : ""}
        </p>
      )}
      {row.expired && <p>{t("carbon.expired_note")}</p>}
      <DealList deals={row.provenance.deals} t={t} locale={locale} />
    </>
  );
}

function optionLine(row: CarbonOptionRowDTO, t: Translate, locale: string): string {
  const strikes =
    row.strike_low === null
      ? ""
      : row.strike_low === row.strike_high
        ? ` · ${t("carbon.strike")} ${formatPrice(row.strike_low, row.unit, locale)}`
        : ` · ${t("carbon.strike")} ${formatPrice(row.strike_low, row.unit, locale)} – ${formatPrice(row.strike_high, row.unit, locale)}`;
  return `${t("carbon.long_notional")} ${formatTonnes(row.long_notional_t, locale).replace("+", "")} t · ${t("carbon.short_notional")} ${formatTonnes(row.short_notional_t, locale).replace("+", "")} t${strikes}`;
}

/**
 * The carbon desk's position (EUA, UKA): net tonnes per book and contract, read from the ETRM's
 * deals. The ETRM is the record; this is a read copy. Valued at the firm's own end-of-day mark,
 * else the licensed forward the reader may see (indicative), else not valued, with the source on
 * demand. Options are shown by notional: their delta is not computed.
 */
export function CarbonPositionsPanel({ t }: { t: Translate }) {
  const { i18n } = useTranslation();
  const [data, setData] = useState<CarbonPositionsDTO | null>(null);
  useEffect(() => {
    let live = true;
    api.carbonPositions().then((response) => live && setData(response.data)).catch(() => live && setData(null));
    return () => {
      live = false;
    };
  }, []);
  if (data === null) return null; // the server has no database, or the read failed

  const locale = formattingLocale(i18n.language);
  const day = (value: string) => formatGasDay(value, i18n.language, true);
  return (
    <section className="workspace-panel settings-panel carbon-positions-panel" aria-labelledby="carbon-title" data-carbon-positions="">
      <h2 id="carbon-title">{t("carbon.title")}</h2>
      <p className="panel-copy">{t("carbon.copy")}</p>
      {data.rows.length === 0 && data.options.length === 0 ? (
        <p className="settings-backend-message">{t("carbon.empty")}</p>
      ) : (
        <>
          {data.totals.length > 0 && (
            <ul className="carbon-totals" aria-label={t("carbon.totals")}>
              {data.totals.map((total) => {
                const parts = totalParts(total, locale);
                return (
                  <li key={total.allowance}>
                    <strong>{total.allowance}</strong> {parts.net} t · {parts.value}
                    {parts.unvalued !== null && <small className="muted"> · {t("carbon.unvalued", { tonnes: parts.unvalued })}</small>}
                  </li>
                );
              })}
            </ul>
          )}
          <DataGrid
            id="carbon-positions"
            label={t("carbon.title")}
            rows={data.rows}
            rowKey={(row) => `${row.book_id}:${row.allowance}:${row.contract}`}
            density="compact"
            columns={[
              { id: "book", header: t("carbon.book"), rowHeader: true, sortable: true, value: (row) => row.book_id },
              { id: "allowance", header: t("carbon.allowance"), sortable: true, value: (row) => row.allowance },
              {
                id: "contract",
                header: t("carbon.contract"),
                sortable: true,
                value: (row) => row.contract,
                render: (row) => (row.kind === "spot" ? t("carbon.contract_spot") : row.contract),
              },
              {
                id: "net",
                header: t("carbon.net"),
                unit: "t",
                type: "number",
                sortable: true,
                value: (row) => row.net_t,
                render: (row) => (
                  <span data-side={sideOf(row.net_t)}>
                    {formatTonnes(row.net_t, locale)}
                    {row.pending_delivery_t !== 0 && (
                      <small className="muted"> {t("carbon.pending", { tonnes: formatTonnes(row.pending_delivery_t, locale) })}</small>
                    )}
                  </span>
                ),
              },
              {
                id: "price",
                header: t("carbon.price"),
                type: "number",
                value: (row) => row.valuation.price,
                render: (row) => formatPrice(row.valuation.price, row.unit, locale),
              },
              {
                id: "value",
                header: t("carbon.value"),
                type: "number",
                sortable: true,
                value: (row) => row.value,
                render: (row) => formatValue(row.value, row.currency, locale),
              },
              {
                id: "basis",
                header: t("carbon.basis"),
                render: (row) => (
                  <StatusBadge tone={valuationTone(row.valuation.state)}>
                    {t(valuationKey(row.valuation))}
                    {row.valuation.as_of ? ` ${day(row.valuation.as_of)}` : ""}
                  </StatusBadge>
                ),
              },
              {
                id: "from",
                header: t("carbon.from"),
                render: (row) => (
                  <Fold quiet summary={t("carbon.provenance", { count: row.provenance.deals.length })}>
                    {positionProvenance(row, t, locale, day)}
                  </Fold>
                ),
              },
            ]}
          />
          {data.options.length > 0 && (
            <>
              <h3>{t("carbon.options_title")}</h3>
              <DataGrid
                id="carbon-options"
                label={t("carbon.options_title")}
                rows={data.options}
                rowKey={(row) => `${row.book_id}:${row.allowance}:${row.contract}:${row.option_type}`}
                density="compact"
                columns={[
                  { id: "book", header: t("carbon.book"), rowHeader: true, sortable: true, value: (row) => row.book_id },
                  { id: "allowance", header: t("carbon.allowance"), sortable: true, value: (row) => row.allowance },
                  { id: "contract", header: t("carbon.contract"), sortable: true, value: (row) => row.contract },
                  { id: "type", header: t("carbon.option_type"), value: (row) => (row.option_type ? t(`carbon.option_${row.option_type}`) : "") },
                  { id: "notional", header: t("carbon.notional"), render: (row) => optionLine(row, t, locale) },
                  { id: "delta", header: t("carbon.delta"), render: () => <span className="muted">{t("carbon.delta_not_computed")}</span> },
                  {
                    id: "from",
                    header: t("carbon.from"),
                    render: (row) => (
                      <Fold quiet summary={t("carbon.provenance", { count: row.provenance.deals.length })}>
                        <DealList deals={row.provenance.deals} t={t} locale={locale} />
                      </Fold>
                    ),
                  },
                ]}
              />
            </>
          )}
          <p className="settings-backend-message">{t("carbon.etrm_record", { day: day(data.as_of) })}</p>
        </>
      )}
    </section>
  );
}
