/**
 * The desk line under the top bar (design amendment 4), in every area: P&L today (an estimate),
 * the largest mandate use or a breach, and the selected contract's net position. Each figure
 * opens where it is worked on (Book). Reads Today's shared read and the position ladder's (the
 * same cached reads the board makes; no request of its own beyond them).
 *
 * A figure moved by a simulated mark carries the sim tag (rule 17, review item 3); the selected
 * contract's nets are read live, and "flat" is not "no deals" (review item 8).
 */
import { useMemo } from "react";

import { api } from "@/api/client";
import { readKey, useCachedRead } from "@/app/data/readCache";
import { useDeskToday } from "@/app/hooks/useDeskToday";
import { deskLine, selectionNets, type DeskLineFigure } from "@/app/model/deskLineModel";
import { BOARD_HUBS, boardContracts, gasDayOf, positionOnBoard } from "@/app/model/traderBoardModel";
import { formatMeasure } from "@/app/time/valueFormat";
import { ValueMark } from "@/components/ui";
import { useDeskSelection } from "@/stores/deskSelection";

type Translate = (key: string, options?: Record<string, unknown>) => string;

function figureText(figure: DeskLineFigure, kind: "money" | "volume" | "pct"): string {
  if (figure.value === null || figure.value === undefined) return "–";
  if (kind === "pct") return `${Math.round(figure.value)}%`;
  return formatMeasure(kind === "money" ? "pnl" : "volume", figure.value, { signed: true, decimals: 0, unit: figure.unit ?? null });
}

function SimTag({ t }: { t: Translate }) {
  return (
    <span className="ds-cell-mark desk-line-sim" data-state="simulated" title={t("board.sim_long")}>
      <span aria-hidden="true">{t("board.sim")}</span>
      <span className="ds-visually-hidden">{t("board.sim_long")}</span>
    </span>
  );
}

export function DeskLine({ t, enabled, onOpenBook }: { t: Translate; enabled: boolean; onOpenBook: (task: "position" | "limits") => void }) {
  const desk = useDeskToday(enabled);
  const contractKey = useDeskSelection((state) => state.contractKey);
  const ladder = useCachedRead(enabled && contractKey ? readKey("/portfolio/position-ladder", { months: 15 }) : null, (signal) => api.positionLadder(15, { signal }).then((r) => r.data));
  const gasDay = gasDayOf(Date.now());
  const contracts = useMemo(() => boardContracts(gasDay), [gasDay]);
  const chosen = useMemo(() => {
    const contract = contracts.find((item) => item.key === contractKey) ?? null;
    const rows = ladder.data?.rows ?? null;
    return selectionNets(contract, rows ? positionOnBoard(rows, contracts, BOARD_HUBS) : null, rows ? rows.length : null, BOARD_HUBS);
  }, [contracts, contractKey, ladder.data]);
  if (!enabled) return null;
  const line = deskLine(desk.today, chosen ? { contract: chosen.contract, nets: chosen.nets } : null);
  return (
    <div className="desk-line" role="region" aria-label={t("deskline.label")} data-desk-line>
      <button type="button" className="desk-line-item" data-desk-line-item="pnl" onClick={() => onOpenBook("position")}>
        <span className="desk-line-name">{t("deskline.pnl")}</span>
        {line.pnl.length === 0 ? (
          <span className="nx-nosrc">{desk.loading && !desk.today ? t("board.reading") : t("deskline.no_deals")}</span>
        ) : (
          line.pnl.map((figure) => (
            <span key={figure.unit ?? ""} className="desk-line-value num" data-stale={figure.stale ? "true" : undefined} data-simulated={figure.simulated ? "true" : undefined}>
              {figureText(figure, "money")}
              <ValueMark kind={figure.stale ? "stale" : "estimate"} />
              {figure.simulated ? <SimTag t={t} /> : null}
            </span>
          ))
        )}
      </button>
      <button type="button" className="desk-line-item" data-desk-line-item="mandate" data-breach={line.mandate?.breach ? "true" : undefined} onClick={() => onOpenBook("limits")}>
        <span className="desk-line-name">{line.mandate?.breach ? t("deskline.breach") : t("deskline.mandate")}</span>
        {line.mandate ? (
          <span className="desk-line-value" data-simulated={line.mandate.simulated ? "true" : undefined}>
            <span className="num">{figureText(line.mandate, "pct")}</span> <span className="nx-quiet">{line.mandate.name}</span>
            {line.mandate.breaches > 1 ? <span className="nx-quiet"> · {t("deskline.breaches", { count: line.mandate.breaches })}</span> : null}
            {line.mandate.simulated ? <SimTag t={t} /> : null}
          </span>
        ) : (
          <span className="nx-nosrc">{t("deskline.no_mandate")}</span>
        )}
      </button>
      <button type="button" className="desk-line-item" data-desk-line-item="position" data-position-state={chosen?.state} onClick={() => onOpenBook("position")}>
        <span className="desk-line-name">
          {line.position
            ? line.position.selected
              ? t("deskline.position_selected", { contract: line.position.contract })
              : t("deskline.position_front", { contract: line.position.contract })
            : t("deskline.position")}
        </span>
        {chosen ? (
          chosen.state === "reading" ? (
            <span className="nx-quiet">{t("board.reading")}</span>
          ) : chosen.state === "no_deals" ? (
            <span className="nx-nosrc">{t("deskline.no_deals")}</span>
          ) : chosen.state === "flat" ? (
            <span className="desk-line-value">{t("deskline.flat")}</span>
          ) : (
            <span className="desk-line-value num">
              {chosen.nets.filter((item) => item.net !== null).map((item, index) => (
                <span key={item.hub}>
                  {index > 0 ? " · " : ""}
                  {item.hub} {figureText({ value: item.net, unit: item.unit }, "volume")}
                </span>
              ))}
            </span>
          )
        ) : line.position && line.position.value !== null ? (
          <span className="desk-line-value num" data-stale={line.position.stale ? "true" : undefined} data-simulated={line.position.simulated ? "true" : undefined}>
            {figureText(line.position, "volume")}
            {line.position.stale ? <ValueMark kind="stale" /> : null}
            {line.position.simulated ? <SimTag t={t} /> : null}
          </span>
        ) : (
          <span className="nx-nosrc">{t("opp.position.none")}</span>
        )}
      </button>
    </div>
  );
}
